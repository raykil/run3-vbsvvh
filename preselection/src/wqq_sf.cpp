#include "wqq_sf.h"
#include "category_weight.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <stdexcept>

#include "ROOT/RVec.hxx"
#include "correction.h"

using ROOT::VecOps::RVec;

namespace {

constexpr const char *kConfigPath = "applywqqsf.yaml";
constexpr const char *kPayloadDir = "corrections/scalefactors/WqqSF/";
const std::array<std::string, 6> kYears = {"2016preVFP", "2016postVFP", "2017", "2018", "2024Prompt", "2025"};
// Eras with no Wqq SF measurement yet, which get SFs of 1 instead of an error.
const std::set<std::string> kYearsWithoutPayload = {"2022Re-recoBCD", "2022Re-recoE+PromptFG", "2023PromptC",
                                                    "2023PromptD"};
const std::array<std::string, 3> kSystematics = {"nom", "up", "down"};
constexpr double kDenominatorEpsilon = 1.e-8;
// Probe pt for checking at graph construction that every requested WP is in range.
constexpr double kProbePt = 300.;

// The flags sets of one channel.
using WqqSFConfig = std::vector<std::vector<double>>;

struct WqqSFPayload {
    correction::Correction::Ref sf;
    correction::Correction::Ref eff;  // null when the file has no Wqq_eff_MC
};

std::string trim(std::string value) {
    const auto begin = value.find_first_not_of(" \t");
    if (begin == std::string::npos) return "";
    const auto end = value.find_last_not_of(" \t");
    return value.substr(begin, end - begin + 1);
}

// "[0.4, 0.6]" -> {0.4, 0.6}; "[]" -> {}.
std::vector<double> parseNumberList(const std::string &text, const std::string &line) {
    const auto value = trim(text);
    if (value.size() < 2 || value.front() != '[' || value.back() != ']')
        throw std::runtime_error("Invalid applywqqsf.yaml list: " + line);
    std::vector<double> out;
    std::stringstream items(value.substr(1, value.size() - 2));
    std::string item;
    while (std::getline(items, item, ',')) {
        item = trim(item);
        if (item.empty()) continue;
        std::size_t used = 0;
        double wp = 0.;
        try { wp = std::stod(item, &used); } catch (const std::exception &) { used = 0; }
        if (used != item.size()) throw std::runtime_error("Invalid working point '" + item + "' in applywqqsf.yaml: " + line);
        out.push_back(wp);
    }
    return out;
}

// "[[0.6], [0.4, 0.6, 0.8]]" -> {{0.6}, {0.4, 0.6, 0.8}}; "[]" -> {}.
std::vector<std::vector<double>> parseNestedList(const std::string &text, const std::string &line) {
    const auto value = trim(text);
    if (value.size() < 2 || value.front() != '[' || value.back() != ']')
        throw std::runtime_error("Invalid applywqqsf.yaml list: " + line);
    std::vector<std::vector<double>> out;
    const auto inner = value.substr(1, value.size() - 2);
    std::size_t pos = 0;
    while (true) {
        const auto open = inner.find('[', pos);
        if (open == std::string::npos) {
            if (!trim(inner.substr(pos)).empty() && trim(inner.substr(pos)) != ",")
                throw std::runtime_error("Invalid applywqqsf.yaml list: " + line);
            break;
        }
        const auto between = trim(inner.substr(pos, open - pos));
        if (!(between.empty() || (between == "," && !out.empty())))
            throw std::runtime_error("Invalid applywqqsf.yaml list: " + line);
        const auto close = inner.find(']', open);
        if (close == std::string::npos) throw std::runtime_error("Invalid applywqqsf.yaml list: " + line);
        out.push_back(parseNumberList(inner.substr(open, close - open + 1), line));
        pos = close + 1;
    }
    return out;
}

void validateWorkingPoints(const std::vector<double> &wps, const std::string &channel) {
    if (wps.empty()) throw std::runtime_error("Empty flags working-point set for channel " + channel + " in applywqqsf.yaml");
    for (std::size_t i = 1; i < wps.size(); ++i)
        if (!(wps[i - 1] < wps[i]))
            throw std::runtime_error("flags working points must be strictly increasing for channel " + channel + " in applywqqsf.yaml");
}

const std::map<std::string, WqqSFConfig> &applyWqqSFConfig() {
    static const auto config = [] {
        std::ifstream input(kConfigPath);
        if (!input) throw std::runtime_error("Cannot read Wqq SF configuration " + std::string(kConfigPath));
        std::map<std::string, WqqSFConfig> parsed;
        std::string channel, raw;
        while (std::getline(input, raw)) {
            auto line = raw;
            const auto comment = line.find('#');
            if (comment != std::string::npos) line.erase(comment);
            if (trim(line).empty()) continue;
            const bool indented = line.front() == ' ' || line.front() == '\t';
            line = trim(line);
            const auto separator = line.find(':');
            if (separator == std::string::npos) throw std::runtime_error("Invalid applywqqsf.yaml entry: " + raw);
            const auto key = trim(line.substr(0, separator));
            const auto value = trim(line.substr(separator + 1));
            if (!indented) {
                if (key.empty() || !value.empty()) throw std::runtime_error("Invalid applywqqsf.yaml channel line: " + raw);
                if (!parsed.emplace(key, WqqSFConfig{}).second)
                    throw std::runtime_error("Duplicate channel in applywqqsf.yaml: " + key);
                channel = key;
                continue;
            }
            if (channel.empty()) throw std::runtime_error("applywqqsf.yaml entry before any channel: " + raw);
            if (key != "flags")
                throw std::runtime_error("Unknown key '" + key + "' for channel " + channel + " in applywqqsf.yaml (expected flags)");
            auto &sets = parsed.at(channel);
            if (!sets.empty()) throw std::runtime_error("Duplicate flags entry for channel " + channel + " in applywqqsf.yaml");
            sets = parseNestedList(value, raw);
            for (const auto &set : sets) validateWorkingPoints(set, channel);
            for (std::size_t i = 0; i < sets.size(); ++i)
                for (std::size_t j = i + 1; j < sets.size(); ++j)
                    if (sets[i] == sets[j])
                        throw std::runtime_error("Duplicate flags set for channel " + channel + " in applywqqsf.yaml");
        }
        if (parsed.empty()) throw std::runtime_error("applywqqsf.yaml contains no channels");
        return parsed;
    }();
    return config;
}

const WqqSFConfig &wqqSFConfigForChannel(const std::string &channel) {
    const auto &config = applyWqqSFConfig();
    const auto entry = config.find(channel);
    if (entry == config.end()) throw std::runtime_error("Channel " + channel + " is missing from applywqqsf.yaml");
    return entry->second;
}

// 0.6 -> "0p60", 0.785 -> "0p785": at least two decimals, trailing zeros beyond that dropped.
std::string wpToken(double wp) {
    char buffer[32];
    std::snprintf(buffer, sizeof(buffer), "%.4f", wp);
    std::string text(buffer);
    while (text.size() > 4 && text.back() == '0' && text[text.size() - 3] != '.') text.pop_back();
    std::replace(text.begin(), text.end(), '.', 'p');
    return text;
}

std::map<std::string, WqqSFPayload> loadPayloads() {
    std::map<std::string, WqqSFPayload> out;
    for (const auto &year : kYears) {
        const std::string path = std::string(kPayloadDir) + "Wqq_SF_" + year + ".json";
        if (!std::filesystem::exists(path)) continue;
        const auto cset = correction::CorrectionSet::from_file(path);
        WqqSFPayload payload;
        payload.sf = cset->at("Wqq_SF");
        for (const auto &[name, corr] : *cset)
            if (name == "Wqq_eff_MC") payload.eff = corr;
        out.emplace(year, payload);
    }
    return out;
}

bool isTrueW(int gen_match) { return gen_match == 1 || gen_match == 2; }

} // namespace

RNode applyWqqScaleFactors(RNode df, const std::string &channel, bool isData) {
    const WqqSFConfig flag_sets = wqqSFConfigForChannel(channel);
    if (flag_sets.empty()) return df;

    // One branch triple per flags set; output index = 3*triple + systematic.
    std::vector<std::string> stems;
    for (const auto &set : flag_sets) {
        std::string stem = "FatJet_WqqSF_flags";
        for (std::size_t i = 0; i < set.size(); ++i) stem += (i ? "_" : "") + wpToken(set[i]);
        stems.push_back(stem);
    }

    // Checked before the data branch: one configuration is valid for data and MC alike.
    const auto payloads = std::make_shared<const std::map<std::string, WqqSFPayload>>(loadPayloads());
    if (payloads->empty()) throw std::runtime_error("No Wqq SF payloads found in " + std::string(kPayloadDir));
    for (const auto &[year, payload] : *payloads) {
        if (!payload.eff)
            throw std::runtime_error("Channel " + channel + " requests Wqq SF flags, but Wqq_SF_" + year +
                                     ".json has no Wqq_eff_MC (the candle MC efficiency the fail SF needs)");
        for (const auto &set : flag_sets) {
            for (const double wp : set) {
                try {
                    payload.sf->evaluate({wp, kProbePt, 0., std::string("nom")});
                    payload.eff->evaluate({wp, kProbePt});
                } catch (const std::exception &) {
                    throw std::runtime_error("Wqq working point " + std::to_string(wp) + " requested by channel " + channel +
                                             " is outside the measured range of Wqq_SF_" + year + ".json");
                }
            }
        }
    }

    if (isData) {
        for (const auto &stem : stems)
            for (const auto &syst : kSystematics)
                df = df.Define(stem + "_" + syst,
                               [](const RVec<float> &pt) { return RVec<float>(pt.size(), 1.f); }, {"FatJet_pt"});
        return df;
    }

    auto evaluate = [payloads, flag_sets](const std::string &year, const RVec<float> &pt, const RVec<float> &eta,
                                          const RVec<float> &score, const RVec<int> &gen_match) {
        std::vector<RVec<float>> out(3 * flag_sets.size(), RVec<float>(pt.size(), 1.f));
        const auto entry = payloads->find(year);
        for (std::size_t jet = 0; jet < pt.size(); ++jet) {
            if (!isTrueW(gen_match[jet])) continue;
            if (entry == payloads->end()) {
                // 2022/2023 have no Wqq SF measurement yet: leave the SFs at 1 (variations
                // equal the nominal) so these eras stay runnable. Any other era still throws.
                if (!kYearsWithoutPayload.count(year))
                    throw std::runtime_error("No Wqq SF payload Wqq_SF_" + year + ".json for a true W jet");
                static std::atomic_flag warned = ATOMIC_FLAG_INIT;
                if (!warned.test_and_set())
                    std::cout << "Warning: no Wqq SF payload for " << year << " in " << kPayloadDir
                              << "; Wqq SFs and their variations are set to 1 for true W jets." << std::endl;
                continue;
            }
            const auto &payload = entry->second;
            const double jet_pt = pt[jet], jet_eta = eta[jet];

            std::size_t triple = 0;
            for (const auto &set : flag_sets) {
                std::vector<double> eff;
                std::vector<bool> passed;
                for (const double wp : set) {
                    eff.push_back(payload.eff->evaluate({wp, jet_pt}));
                    passed.push_back(score[jet] > wp);
                }
                for (std::size_t s = 0; s < kSystematics.size(); ++s) {
                    std::vector<double> sfs;
                    for (const double wp : set) sfs.push_back(payload.sf->evaluate({wp, jet_pt, jet_eta, kSystematics[s]}));
                    const auto result = cumulativeWPCategoryWeight(sfs, eff, passed, kDenominatorEpsilon);
                    if (result.status != CategoryWeightStatus::Ok) {
                        std::ostringstream message;
                        message << "Invalid Wqq SF category weight (status " << static_cast<int>(result.status)
                                << ") for year " << year << ", pt " << jet_pt << ", score " << score[jet]
                                << ", systematic " << kSystematics[s];
                        throw std::runtime_error(message.str());
                    }
                    out[3 * triple + s][jet] = static_cast<float>(result.value);
                }
                ++triple;
            }
        }
        return out;
    };

    df = df.Define("_wqq_sf", evaluate, {"year", "FatJet_pt", "FatJet_eta", "FatJet_Wqq", "FatJet_genMatch"});
    for (std::size_t triple = 0; triple < stems.size(); ++triple)
        for (std::size_t s = 0; s < kSystematics.size(); ++s)
            df = df.Define(stems[triple] + "_" + kSystematics[s],
                           "_wqq_sf[" + std::to_string(3 * triple + s) + "]");
    return df;
}
