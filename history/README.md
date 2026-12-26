# ISR public edition history

## Recounting the glossaries

[Compare editions](https://0thernes.github.io/erdos142-battlespace-dashboard/history/#glossaries) or read [glossary-counts.json](glossary-counts.json). Each source digest is checked against the history inventory. The counter groups declaration records by repository and kind, checks their source references and reconciles them with the repository totals. The file and line totals are sums of repository fields. A file identifier may be shared by multiple repositories. The campaign count includes rows labelled as campaign staging.

The Markdown comparison reads a printed theorem and lemma pair before the first table when present. A gap of zero checks that sum only. The numbered row count describes table formatting. For example, v83 describes its final suite in a separate section. Its 274 theorems account for the difference between the header breakdown and the JSON total. The v116 table appends 166 theorems in row 122 while its introduction retains the v115 breakdown. Both original texts remain available for comparison.

Run `python3 -B -m unittest test_glossary` from the repository root to exercise the decoder and its failure cases. Rebuild with `python3 -B history/build_history.py` followed by `python3 -B build.py`. The history builder requires complete Git history. These checks cannot establish proof correctness, uniqueness across repositories, or current CI status.

## Archive policy

One historical database within this existing observatory repository. All original public atlas and glossary files remain available at their previous URLs, including immutable revision pointers. [Browse the archive](https://0thernes.github.io/erdos142-battlespace-dashboard/history/), or read history.json. The prior long navigation fragments are stored verbatim in legacy-navigation.json and rendered as historical text, with a destination-grouped reference index preserving every original alias, raw URL, location and occurrence count. Asset destinations appear once; expand aliases to inspect them. The JSON retains exact original labels and links, and the HTML decodes complete entities only for display and search. Dated claims are not current certification. The private research atlas and unpublished data are deliberately excluded. Don't delete or rewrite historical source files.
Reproduce: python3 -B history/build_history.py --check and python3 -B history/test_history.py from the repository root; regenerate the dashboard with build.py.
