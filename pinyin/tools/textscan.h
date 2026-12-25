// 计数工具共用：UTF-8 解码、码点字典树、按块取任务的多线程循环。
#pragma once
#include <algorithm>
#include <atomic>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <sstream>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

using u32 = uint32_t;
using u64 = uint64_t;

inline void decode(const std::string &s, std::vector<u32> &out) {
    out.clear();
    for (size_t i = 0; i < s.size();) {
        unsigned char c = s[i];
        int n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
        u32 v = n == 1 ? c : c & (0xFF >> (n + 1));
        for (int k = 1; k < n && i + k < s.size(); k++) v = v << 6 | (s[i + k] & 0x3F);
        out.push_back(v);
        i += n;
    }
}

inline void encode(std::string &o, u32 c) {
    if (c < 0x80) {
        o += c;
    } else if (c < 0x800) {
        o += 0xC0 | c >> 6;
        o += 0x80 | (c & 63);
    } else if (c < 0x10000) {
        o += 0xE0 | c >> 12;
        o += 0x80 | (c >> 6 & 63);
        o += 0x80 | (c & 63);
    } else {
        o += 0xF0 | c >> 18;
        o += 0x80 | (c >> 12 & 63);
        o += 0x80 | (c >> 6 & 63);
        o += 0x80 | (c & 63);
    }
}

inline u64 mix64(u64 x) {
    x *= 0x9E3779B97F4A7C15ull;
    return x ^ (x >> 31);
}

// (结点, 码点) → 子结点 的开放寻址表；0 号是根，也用来表示「没有」。
struct Trie {
    std::vector<u64> key;
    std::vector<u32> val;
    std::vector<int> id;  // 结点对应的词条下标，-1 表示只是前缀
    u64 mask;
    explicit Trie(size_t nodes) {
        size_t c = std::bit_ceil(nodes * 2);
        key.assign(c, 0);
        val.assign(c, 0);
        mask = c - 1;
        id.assign(1, -1);
    }
    u32 get(u32 p, u32 c) const {
        u64 k = ((u64)p << 21 | c) + 1;
        for (u64 i = mix64(k) & mask;; i = (i + 1) & mask) {
            if (key[i] == k) return val[i];
            if (!key[i]) return 0;
        }
    }
    u32 add(const std::vector<u32> &word) {
        u32 p = 0;
        for (u32 c : word) {
            u64 k = ((u64)p << 21 | c) + 1;
            for (u64 i = mix64(k) & mask;; i = (i + 1) & mask) {
                if (key[i] == k) {
                    p = val[i];
                    break;
                }
                if (!key[i]) {
                    key[i] = k;
                    val[i] = id.size();
                    p = val[i];
                    id.push_back(-1);
                    break;
                }
            }
        }
        return p;
    }
};

inline std::vector<std::string> read_lines(const char *path) {
    std::ifstream f(path);
    if (!f) {
        fprintf(stderr, "打不开 %s\n", path);
        exit(1);
    }
    std::vector<std::string> v;
    for (std::string l; std::getline(f, l);) v.push_back(l);
    return v;
}

inline size_t code_points(const std::vector<std::string> &lines) {
    size_t n = 1;
    for (auto &l : lines) n += l.size() / 2 + 1;
    return n;
}

inline int workers() {
    const char *e = getenv("JOBS");
    int n = e ? atoi(e) : std::thread::hardware_concurrency() / 2;
    return std::max(1, n);
}

// body(线程号, 行号) 覆盖 [0, n)。
inline void each_line(size_t n, const std::function<void(int, size_t)> &body) {
    std::atomic<size_t> next{0};
    std::vector<std::thread> pool;
    for (int t = 0; t < workers(); t++)
        pool.emplace_back([&, t] {
            for (size_t s; (s = next.fetch_add(64)) < n;)
                for (size_t d = s; d < std::min(n, s + 64); d++) body(t, d);
        });
    for (auto &t : pool) t.join();
}

// 一元模型的最优切分。lp[词条] ≤ 0 才参与切分；oov 是切出一个未收录单字的代价。
struct Segmenter {
    std::vector<double> best;
    std::vector<int> from, word;
    void run(const std::vector<u32> &s, const Trie &t, const std::vector<float> &lp, double oov, int maxlen) {
        int n = s.size();
        best.assign(n + 1, -1e18);
        from.assign(n + 1, 0);
        word.assign(n + 1, -1);
        best[0] = 0;
        for (int i = 0; i < n; i++) {
            if (best[i] - oov > best[i + 1]) {
                best[i + 1] = best[i] - oov;
                from[i + 1] = i;
                word[i + 1] = -1;
            }
            u32 p = 0;
            for (int j = i; j < n && j < i + maxlen; j++) {
                if (!(p = t.get(p, s[j]))) break;
                int e = t.id[p];
                if (e >= 0 && lp[e] <= 0 && best[i] + lp[e] > best[j + 1]) {
                    best[j + 1] = best[i] + lp[e];
                    from[j + 1] = i;
                    word[j + 1] = e;
                }
            }
        }
    }
};

// 读「词 次数 …」词典，词条编号接在已有的后面；返回每个词条的对数概率，非词典词条记 1（不参与切分）。
inline std::vector<float> load_dict(const char *path, Trie &t, size_t &n) {
    std::vector<std::pair<int, double>> rows;
    std::vector<u32> u;
    double total = 0;
    for (auto &l : read_lines(path)) {
        auto sp = l.find(' ');
        if (sp == std::string::npos) continue;
        double c = atof(l.c_str() + sp + 1) + .5;
        decode(l.substr(0, sp), u);
        u32 p = t.add(u);
        if (t.id[p] < 0) t.id[p] = n++;
        rows.push_back({t.id[p], c});
        total += c;
    }
    std::vector<float> lp(n, 1);
    for (auto &[i, c] : rows) lp[i] = std::log(c / total);
    return lp;
}
