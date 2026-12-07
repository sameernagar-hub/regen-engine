# Resume fonts

Computer Modern, the face of Jake's Resume LaTeX template, as TrueType so ReportLab can embed it with a
ToUnicode map (every glyph extracts as its character, which ATS parsers need).

| File | Source |
|---|---|
| cmr.ttf | KaTeX_Main-Regular.ttf |
| cmb.ttf | KaTeX_Main-Bold.ttf |
| cmi.ttf | KaTeX_Main-Italic.ttf |
| cmbi.ttf | KaTeX_Main-BoldItalic.ttf |

From the KaTeX project (https://github.com/KaTeX/KaTeX), distributed under the MIT License.
The italic faces lack `| $ < > \ { } `` ` ``, so `resume.ital()` keeps such text upright.
Bullets use Vera.ttf, bundled with ReportLab (Bitstream Vera license), because these faces have no U+2022.
