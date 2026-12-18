# CAD models

SolidWorks parts, assemblies and drawing files for the phantom, its tooling and the test stand. The folders follow the drawing sets in `../drawings/`: folders C.1 to C.5 match the Appendix C sections of the thesis, and `Test stand` matches the stand in Figure 5.1.

| Folder | Contents | Drawing file |
|---|---|---|
| `C.1 Assembled actuator/` | Straight McKibben actuator: tube, braided sleeve, end cap, barbed connector and assembly | `McKibben drawings.SLDDRW` |
| `C.2 Tube mould/` | Core rod (`bar`), lower and upper plates (`tubeA`, `tubeB`) and mould assembly (`装配体1`) | `Tube mould - A4.SLDDRW` |
| `C.3 Gallbladder core/` | Water-soluble inner core, the two mould halves, M3 fasteners and mould assembly; STL files of the core and mould halves for printing | `GB mould - A4.SLDDRW` |
| `C.4 Assembly fixture/` | Upper seat and lower base (revision R5) | `R5.SLDDRW` |
| `C.5 Ring connectors/` | Gallbladder body (S00), the four ring actuators R1–R4 with their connectors, tubes and braids, and the full phantom assembly | `GB system - A4.SLDDRW` |
| `Test stand/` | Stand base, upright and beam, gallbladder mounting plate, tubing, outlet tee and pressure transducer, load cell platform and collection beaker, with the phantom assembly | `GB stand - assembly.SLDDRW` |

Notes:

- Keep each folder together and open the assemblies and drawings from inside it. File names are those referenced by the assemblies and drawings; renaming a file breaks those references.
- The tube mould assembly references standard M8 bolts, nuts and washers from the SolidWorks Toolbox (GB/T 5783, GB/T 6174, GB/T 95). They are not included, so the assembly opens with those components missing. The bolts are M8 × 35 mm (Section 3.5.2).
- `REF_` parts in `Test stand/` are fastener envelopes drawn without threads, for reference only.
- `Test stand/` holds its own copies of the phantom parts because its ring actuator and phantom assembly files differ from those in `C.5 Ring connectors/`. The part files are identical to those in `C.5 Ring connectors/`.
- The files were saved in SolidWorks 2026 and cannot be opened in earlier versions. STL exports of the gallbladder body and the four ring actuators are in `../models/stl/`.
