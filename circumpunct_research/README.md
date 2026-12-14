# Circumpunct research

Ashman Roonz · [Fractal Reality](https://fractalreality.ca/) · [Scale-Invariant Architecture](../docs/scale_invariant_architecture.html)

This collection brings together research drafts, computational experiments, results and figures for the Circumpunct Framework. A result describes what happened under a particular model's assumptions. Extending it to physical systems or consciousness requires independent evidence.

## Where to start

- [Research synthesis](documents/Circumpunct_Research_Synthesis_Revised.docx) surveys the project.
- [Recursive Ternary Mereology](documents/Recursive_Ternary_Mereology_v0.2.docx) explores relationships among parts, wholes and larger wholes.
- [Spacetime](documents/Fractal_Reality_Spacetime_v0.8.docx) and [The Foundational Trinity](documents/Fractal_Reality_The_Foundational_Trinity_v0.23.docx) develop the geometric models.
- [Recursive Circumpunct Intelligence](documents/Fractal_Reality_Recursive_Circumpunct_Intelligence_Research_v0.3.docx) covers the AI research. See the [RCI experiment notes](experiments/rci_v0_7_README.md) for an earlier prototype.

## Files

| Folder | Contents |
| --- | --- |
| [documents](documents/) | 186 research documents, including earlier revisions |
| [experiments](experiments/) | 955 scripts, tables, results, logs and notes |
| [labs](labs/) | 10 interactive HTML labs to open locally |
| [archives](archives/) | 210 original research archives plus a collection of 38 Digital Circumpunct source bundles |
| [figures](figures/) | 358 figures in seven ZIP files |

The [file index](index.csv) lists original filenames, sizes and storage locations. Numbered copies with different contents are retained. Scripts come from different studies and may have different dependencies. Check the corresponding notes or archive before running a study in a separate working directory.

## Restore and verify

Seven large ZIP files are stored in numbered parts under [archives/parts](archives/parts/). After downloading the entire research directory, run the following from that directory with Python 3.

```sh
python restore.py
```

The script rebuilds missing ZIPs, leaves existing files alone and checks the collection against [SHA256SUMS](SHA256SUMS). It uses only the Python standard library. Extract the figures and Digital Circumpunct source collections separately as needed.
