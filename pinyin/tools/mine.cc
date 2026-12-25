// mine <jieba 词典> <最少次数> <输出> <语料...>
// 切词后相邻 2–4 个词、共不超过 7 个汉字的连串里，出现够次数的。
// 走两遍：先用 4 GB 的计数草图估次数，再只收估数够的串，省去把所有串都放进内存。
#include "textscan.h"

int main(int argc, char **argv) {
    if (argc < 5) return fprintf(stderr, "用法: mine <jieba 词典> <最少次数> <输出> <语料...>\n"), 1;
    Trie trie(2000000);
    size_t n = 0;
    auto lp = load_dict(argv[1], trie, n);
    const int least = std::min(255, atoi(argv[2]));
    std::vector<std::string> docs;
    for (int i = 4; i < argc; i++)
        for (auto &l : read_lines(argv[i])) docs.push_back(std::move(l));
    const u64 mask = (1ull << 32) - 1;
    std::vector<std::atomic<uint8_t>> sketch(mask + 1);
    struct Part {
        std::unordered_map<std::string, u32> hit;
        std::vector<u32> s;
        std::vector<int> cut;
        Segmenter seg;
    };
    std::vector<Part> parts(workers());
    for (int pass = 0; pass < 2; pass++)
        each_line(docs.size(), [&](int t, size_t d) {
            Part &q = parts[t];
            auto &s = q.s;
            decode(docs[d], s);
            q.seg.run(s, trie, lp, 18, 16);
            q.cut.clear();
            for (int i = s.size(); i > 0; i = q.seg.from[i]) q.cut.push_back(i);
            q.cut.push_back(0);
            std::reverse(q.cut.begin(), q.cut.end());
            for (size_t x = 0; x + 1 < q.cut.size(); x++) {
                u64 h = 7;
                int start = q.cut[x];
                bool han = true;
                for (size_t y = x + 1; y < q.cut.size() && y <= x + 4 && q.cut[y] - start <= 7; y++) {
                    for (int p = q.cut[y - 1]; p < q.cut[y]; p++) {
                        han &= s[p] >= 0x4E00 && s[p] <= 0x9FFF;
                        h = mix64(h * 31 + s[p]);
                    }
                    if (!han) break;
                    if (y == x + 1) continue;
                    auto &c = sketch[h & mask];
                    uint8_t v = c.load(std::memory_order_relaxed);
                    if (pass == 0) {
                        while (v < 255 && !c.compare_exchange_weak(v, v + 1, std::memory_order_relaxed)) {
                        }
                    } else if (v >= least) {
                        std::string o;
                        for (int p = start; p < q.cut[y]; p++) encode(o, s[p]);
                        q.hit[o]++;
                    }
                }
            }
        });
    std::unordered_map<std::string, u32> all;
    for (auto &p : parts) {
        for (auto &[w, c] : p.hit) all[w] += c;
        p.hit.clear();
    }
    std::vector<std::string> out;
    for (auto &[w, c] : all)
        if ((int)c >= least) out.push_back(w);
    std::sort(out.begin(), out.end());
    std::ofstream o(argv[3]);
    for (auto &w : out) o << w << '\n';
    printf("挖出 %zu 条\n", out.size());
}
