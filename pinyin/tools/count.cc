// count <词条表> <jieba 词典> <语料> <输出.tsv>
// 每个词条一行：词条、出现次数、两端都落在切词边界上的次数、出现的篇数、左邻字种类、右邻字种类（各最多 64）。
#include "textscan.h"

int main(int argc, char **argv) {
    if (argc != 5) return fprintf(stderr, "用法: count <词条表> <jieba 词典> <语料> <输出.tsv>\n"), 1;
    auto entries = read_lines(argv[1]);
    Trie trie(code_points(entries) + 2000000);
    std::vector<u32> u;
    for (size_t i = 0; i < entries.size(); i++) {
        decode(entries[i], u);
        trie.id[trie.add(u)] = i;
    }
    size_t total = entries.size();
    auto lp = load_dict(argv[2], trie, total);
    auto docs = read_lines(argv[3]);
    const size_t n = entries.size();
    struct Part {
        std::vector<u32> raw, aligned, docs, last;
        std::vector<u64> left, right;
        std::vector<u32> s;
        std::vector<char> cut;
        Segmenter seg;
    };
    std::vector<Part> parts(workers());
    for (auto &p : parts) {
        p.raw.assign(n, 0);
        p.aligned = p.docs = p.last = p.raw;
        p.left.assign(n, 0);
        p.right = p.left;
    }
    each_line(docs.size(), [&](int t, size_t d) {
        Part &q = parts[t];
        auto &s = q.s;
        decode(docs[d], s);
        int len = s.size();
        q.seg.run(s, trie, lp, 18, 16);
        q.cut.assign(len + 1, 0);
        for (int i = len; i > 0; i = q.seg.from[i]) q.cut[i] = 1;
        q.cut[0] = 1;
        for (int i = 0; i < len; i++) {
            u32 p = 0;
            for (int j = i; j < len && j < i + 16; j++) {
                if (!(p = trie.get(p, s[j]))) break;
                int e = trie.id[p];
                if (e < 0 || e >= (int)n) continue;
                q.raw[e]++;
                if (!q.cut[i] || !q.cut[j + 1]) continue;
                q.aligned[e]++;
                if (q.last[e] != d + 1) {
                    q.last[e] = d + 1;
                    q.docs[e]++;
                }
                q.left[e] |= 1ull << (mix64(i ? s[i - 1] : 1) >> 20 & 63);
                q.right[e] |= 1ull << (mix64(j + 1 < len ? s[j + 1] : 1) >> 20 & 63);
            }
        }
    });
    FILE *o = fopen(argv[4], "w");
    for (size_t e = 0; e < n; e++) {
        u64 a = 0, b = 0, c = 0, l = 0, r = 0;
        for (auto &q : parts) {
            a += q.raw[e];
            b += q.aligned[e];
            c += q.docs[e];
            l |= q.left[e];
            r |= q.right[e];
        }
        fprintf(o, "%s\t%llu\t%llu\t%llu\t%d\t%d\n", entries[e].c_str(), (unsigned long long)a, (unsigned long long)b,
                (unsigned long long)c, std::popcount(l), std::popcount(r));
    }
    return fclose(o) ? 1 : 0;
}
