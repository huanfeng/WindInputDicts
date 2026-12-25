// em <词表.tsv> <轮数> <输出.tsv> <语料[,语料...]=份额 ...>
// 以词表里的次数为初值，反复「按当前词频切分全部语料 → 重新计数」。每处文字只归一个词，
// 不会像直接数出现次数那样，把长词里含着的短词也算一遍。
// 各组语料先折成每百万字次数，再按份额合并。
#include "textscan.h"

int main(int argc, char **argv) {
    if (argc < 5) return fprintf(stderr, "用法: em <词表.tsv> <轮数> <输出.tsv> <语料=份额 ...>\n"), 1;
    auto rows = read_lines(argv[1]);
    Trie trie(code_points(rows));
    std::vector<std::string> words;
    std::vector<double> freq;
    std::vector<u32> u;
    for (auto &l : rows) {
        auto tab = l.find('\t');
        std::string w = l.substr(0, tab);
        decode(w, u);
        u32 p = trie.add(u);
        if (trie.id[p] >= 0) continue;
        trie.id[p] = words.size();
        words.push_back(w);
        freq.push_back(atof(l.c_str() + tab + 1));
    }
    struct Group {
        std::vector<std::string> docs;
        double share, chars = 0;
    };
    std::vector<Group> groups;
    for (int i = 4; i < argc; i++) {
        std::string s = argv[i], path;
        auto eq = s.find('=');
        Group g;
        g.share = atof(s.c_str() + eq + 1);
        std::stringstream paths(s.substr(0, eq));
        while (std::getline(paths, path, ','))
            for (auto &l : read_lines(path.c_str())) {
                g.chars += l.size() / 3.;
                g.docs.push_back(std::move(l));
            }
        groups.push_back(std::move(g));
    }
    const size_t n = words.size();
    struct Part {
        std::vector<u32> count, s;
        Segmenter seg;
    };
    for (int round = atoi(argv[2]); round > 0; round--) {
        double total = 0;
        for (double x : freq) total += x;
        std::vector<float> lp(n);
        for (size_t i = 0; i < n; i++) lp[i] = std::log(std::max(freq[i], 1e-4) / total);
        std::vector<double> next(n, 0.);
        for (auto &g : groups) {
            std::vector<Part> parts(workers());
            for (auto &p : parts) p.count.assign(n, 0);
            each_line(g.docs.size(), [&](int t, size_t d) {
                Part &q = parts[t];
                decode(g.docs[d], q.s);
                q.seg.run(q.s, trie, lp, 25, 12);
                for (int i = q.s.size(); i > 0; i = q.seg.from[i]) {
                    int a = q.seg.from[i];
                    if (q.seg.word[i] < 0) continue;
                    // 跟在数字、字母后面的单字（30度）不算，拼音打字不会这样来
                    if (i - a == 1 && a > 0 && q.s[a - 1] < 0x80 && isalnum(q.s[a - 1])) continue;
                    q.count[q.seg.word[i]]++;
                }
            });
            for (size_t e = 0; e < n; e++) {
                double x = 0;
                for (auto &p : parts) x += p.count[e];
                next[e] += g.share * std::max(0., x - .3) / g.chars * 1e6;
            }
        }
        freq = next;
        fprintf(stderr, "还剩 %d 轮\n", round - 1);
    }
    FILE *o = fopen(argv[3], "w");
    for (size_t e = 0; e < n; e++) fprintf(o, "%s\t%.5f\n", words[e].c_str(), freq[e]);
    return fclose(o) ? 1 : 0;
}
