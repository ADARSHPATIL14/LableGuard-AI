# LabelGuard AI code audit

## 1. Executive Summary

The local inspection workflow passed real Flask, SQLite, OpenCV, Tesseract, and Chromium testing. The most consequential application fixes prevent photo count from becoming proof of legal non-compliance, prevent unsupported AI values from replacing observed evidence, and preserve manual corrections on an OCR retry.

The overall verdict is **PARTIAL**. Difficult real labels still require physical review, live Gemini connectivity failed, and MySQL was outside the verified environment.

The original test suite had a database isolation defect. During this audit it inserted four synthetic product rows into the development database. The test now uses an explicit temporary SQLite file. The four inserted rows are documented in section 8 and remain in place. All 18 original upload hashes matched before and after testing.

## 2. Project Architecture

| Entry point | Dependency and data flow |
| --- | --- |
| React Router in `src/App.jsx` | Landing and workspace routes render existing pages and components. `AppContext` maintains workspace preferences, global search, activities and temporary previews. |
| New Inspection → Processing → Results | `src/services/api.js` sends multipart images and polls the Flask inspection routes. Vite proxies `/api` to port 5001. |
| Flask factory and blueprints | `app/__init__.py` configures CORS, SQLAlchemy, migrations and API errors. Routes resolve the default workspace and enforce ownership filters. |
| Upload and OCR | `image_service` validates and stores original bytes, then `inspection_service` coordinates preprocessing, Tesseract, and `text_processing`. Original image bytes remain available as evidence. |
| Extraction and evaluation | `extraction_service` evaluates OCR by image and optionally checks grounded Gemini responses. `compliance_service` reads structured declarations and seeded rule definitions, then stores findings. |
| Persistence | Users own products, inspections and reports. Inspections own images, declarations, findings and reports. Declarations link to source images. Findings optionally link to declarations and rules. SQLite runs the verified local workflow. |
| Results and PDF | Inspection and report routes serialize ORM data. Results display candidates, confidence, evidence and reviewer corrections. ReportLab builds downloadable evidence reports. |
| Secondary views | Dashboard, history, products, analytics, reports and settings call the corresponding Flask blueprints. |

The inventory covered the application sources, route and model definitions, migrations, tests, configuration, documentation, distribution inputs, and uploaded files. `src/data/mockData.js` retains unused example fixtures alongside constants still imported by production pages. The three OCR output files and `output.txt` are historical artifacts. No runtime import cycle was encountered during app creation, lint, build, or API and browser runs. The delivered workspace lacks Git metadata, so the modified-file inventory comes from the edits performed during the audit.

## 3. Issues Identified

| ID | Severity | File and function | Root cause and impact | Fix and verification |
| --- | --- | --- | --- | --- |
| LG-01 | Critical | `test_workspace.py::test_records_persist_across_app_restart`, `app/__init__.py::create_app` | The test reloaded a configuration module while the factory retained the original imported map. It wrote synthetic products into the development database. | Passed configuration explicitly when creating test apps. Asserted the actual engine database and persisted file. The final suite left the development DB checksum unchanged. |
| LG-02 | Critical | `compliance_service.py::evaluate_inspection` | Two images were treated as complete panel coverage. OCR absence could yield NON_COMPLIANT, and permissive presence or format checks could yield COMPLIANT. | Findings explain gaps and applicability and stay preliminary. The regression reproduced NON_COMPLIANT before the fix and requires NEEDS_REVIEW after it. Unsupported categories remain NOT_ASSESSED. |
| LG-03 | High | `extraction_service.py::_validate_ai_payload` | A valid quote could substantiate a different claimed price and unmatched evidence defaulted to the first photo. | Require a typed, bounded result, a value inside a quoted span, and a span observed on the source photo. Discard unsupported values. The ₹18 versus ₹180 regression and mocked credential-failure test passed. |
| LG-04 | High | `extraction_service.py::_extract_with_regex` | Loose matching allowed serving sizes, metadata, role keywords and unlabelled contact details into declaration results. Date matching stopped after the first date and grouped prices could be truncated. | Scoped patterns to individual photos and explicit headings. Added role-specific and date-specific fields, grouped prices, conflict handling, and batch IDs. Verified with patterned fixtures, actual OCR and provenance checks. |
| LG-05 | High | `inspection_service.py::process_inspection_pipeline` and async job coordination | Force processing deleted declaration records, including corrections. A synchronous request could enter an active job and worker startup could clear cancellation. | Update declaration slots in place, retain corrections, reserve in-flight work, and gate conflicting mutations. Regression verifies correction persistence. Existing asynchronous idempotency and cancel/recovery tests passed. |
| LG-06 | High | `validators.py::validate_uploaded_image`, `image_service.py` | The declared extension selected MIME regardless of decoded content. The upload did not fully decode JPEGs or bound pixel count, and file writes could outlive a failed DB write. | Require matching decoded format, dimensions and full decode; bound image count; constrain file ownership paths; clean written files on errors. Verified multipart rejection and transaction-related tests. |
| LG-07 | High | `image_preprocessing.py`, `ocr_service.py::process_single_image` | Panoramas could exceed the resize cap; deskew expected one Hough array shape and silently skipped other valid shapes. A fallback timeout discarded earlier text. Upright block segmentation missed separate text blocks. | Honor both resize constraints, normalize Hough output shape, bound retries by remaining time, retain earlier usable text, and compare sparse OCR. Verified with real and synthetic images and injected timeout. |
| LG-08 | High | `report_service.py::generate_pdf_report`, `reports.py::generate_report` | PDF metadata could overflow, Helvetica could lose the rupee sign, evidence captions could split from thumbnails, PDF failures could leave a partial file, and the old report test ignored a failed OCR request. | Wrapped cells, embedded a compatible font where available, grouped captions and thumbnails, kept source and rule detail, and cleaned partial files. Corrected the report test and rendered browser-downloaded PDF pages. |
| LG-09 | Medium | `inspections.py`, `products.py`, `settings.py`, `validators.py::json_fields` | Arrays or wrong field types could raise 500s or silently coerce false preferences to true. Recheck could complete an unprocessed inspection. | Added structured request validation, request limits, and readiness gates. Parameterized API regressions and the recheck-before-processing test passed. |
| LG-10 | Medium | `inspections.py::list_inspections`, `serialize_inspection_detail` | History materialized all rows and depended on unstable ordering for equal timestamps; the result issue count added missing declarations to fail findings. | Apply month ranges and pagination in SQL, tie-break by ID, and reuse the findings-based count. Tested cross-year month boundaries and browser history search. |
| LG-11 | Medium | `run.py`, `config/__init__.py`, `workspace_service.py` | The default local workspace listened on all interfaces with development debug enabled. Concurrent first requests could race to create the workspace. | Bind to loopback by default, require explicit debug opt-in, and handle a duplicate default workspace insert. Flask start, app access, CORS and existing settings/workspace tests passed. |
| LG-12 | Medium | `UploadZone.jsx`, `NewInspection.jsx`, `AppContext.jsx`, `InspectionProcessing.jsx` | Preview URLs and camera tracks could outlive their views. The upload hint treated a request limit as a per-image limit. Unrelated processing routes could show the last inspection’s previews. | Bound selected images and bytes, track preview ownership and release capture streams, and key previews to inspection ID. Verified normal browser upload and previews. Physical camera cleanup remained unverified. |
| LG-13 | Medium | `Settings.jsx`, `src/services/api.js`, `LandingPage.jsx`, `InspectionResults.jsx` | Settings only initialized from the first render, non-JSON success responses looked successful to callers, and visible copy described simulation or assumed MySQL. | Use loaded workspace values until edited, validate the API envelope, and update stale copy. Browser verification covered direct settings load, save, reload, and the landing FAQ. |
| LG-14 | Medium | `seed_rules.py`, `compliance_service.py` | Seed metadata described country-of-origin applicability too broadly and reused a generic source reference for food dates. | Updated new seed records and guarded applicability in evaluation. Compared the rule families against government sources in section 7. Existing rule records were kept as historical data. |

## 4. Issues Fixed

- Isolated the persistent-database test and verified its actual database target.
- Changed unsupported legal conclusions into evidence-linked review findings, with separate unreadable, unverified, and unsupported outcomes.
- Tightened Gemini grounding and local extraction, retained corrected values and declaration IDs, and bounded duplicate processing.
- Hardened upload and JSON validation, protected evidence paths, and cleaned failed file writes.
- Fixed panorama resizing and Hough output handling, retained usable OCR after a fallback timeout, and added a sparse OCR comparison.
- Corrected history queries, issue totals, browser upload lifecycles, settings hydration, report layout and download handling, and public descriptions.

## 5. OCR Testing Results

Tesseract reported **5.4.0.20240606**. There were 18 original uploads and six unique byte hashes. All six distinct originals were tested individually. Three detergent panels were also submitted together. Low-resolution, blurred and 90-degree copies were derived from an existing yellow-package photograph. The originals were read directly and never transformed in place.

The test compared raw grayscale, preprocessed grayscale and different segmentation modes on the original photos. Sparse mode improved several panels, for example the processed `c45bb556...` panel moved from 61.5% to 71.1% and the processed `254f6fdd...` panel from 73.9% to 84.5%. It did not consistently recover the actual declarations. The final pipeline uses the sparse pass when its quality score materially improves, and preserves the earlier text if the retry times out. The blurred copy moved from a nominal OCR success at 50.5% to IMAGE_UNREADABLE while retaining its short OCR output.

Visual review of the source photographs showed curved, reflective wrappers and a side-oriented yellow panel. The detergent photo `254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg` visibly shows **NET VOL. 2 L**. OCR did not reliably provide that declaration, even after preprocessing. The detergent contains printed India and Hindustan Unilever text on the reverse panel. Some candidates were truncated or mixed with neighboring copy. Price-stamp digits, decimal placement, food date markings, and full consumer-care details could not be independently confirmed across these photos. No OCR confidence or HTTP 200 was counted as correctness.

### Final real-image runs

| Case | Filename | Pixels | Per-image OCR result | End-to-end | API and assessment |
| --- | --- | --- | --- | --- | --- |
| Original 1 | 7452496b28654dbbbbde0fa4e299ac14.jpeg | 1600?1200 | OCR_SUCCESS ? 67.1% ? 1712 ms | 1.92 s | 200 ? NEEDS_REVIEW |
| Original 2 | 9a6552ff9ffd46069a9e487c5a4200f9.jpeg | 1600?1200 | OCR_SUCCESS ? 56.7% ? 3724 ms | 3.87 s | 200 ? NEEDS_REVIEW |
| Original 3 | c45bb55632854660920e466d60c8e8a5.jpeg | 1600?1200 | OCR_SUCCESS ? 71.1% ? 2952 ms | 3.12 s | 200 ? NEEDS_REVIEW |
| Original 4 | 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg | 1200?1600 | OCR_SUCCESS ? 84.5% ? 1481 ms | 1.63 s | 200 ? NOT_ASSESSED |
| Original 5 | 67fa825754074dc58a88eaaa18e1c053.jpeg | 1200?1600 | OCR_SUCCESS ? 82.8% ? 1975 ms | 2.10 s | 200 ? NOT_ASSESSED |
| Original 6 | bb34aa201c1a4c649801bdc66b3aa2a2.jpeg | 1080?1440 | OCR_SUCCESS ? 79.6% ? 1427 ms | 1.54 s | 200 ? NOT_ASSESSED |
| Three panels from inspection_4 | 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg<br>67fa825754074dc58a88eaaa18e1c053.jpeg<br>bb34aa201c1a4c649801bdc66b3aa2a2.jpeg | 1200?1600<br>1200?1600<br>1080?1440 | OCR_SUCCESS ? 84.5% ? 1396 ms<br>OCR_SUCCESS ? 82.8% ? 1639 ms<br>OCR_SUCCESS ? 79.6% ? 1472 ms | 4.70 s | 200 ? NOT_ASSESSED |
| Derived low resolution | derived-low-resolution.jpg | 420?315 | OCR_SUCCESS ? 51.0% ? 2436 ms | 2.57 s | 200 ? NEEDS_REVIEW |
| Derived blur | derived-blur.jpg | 1600?1200 | IMAGE_UNREADABLE ? 50.5% ? 2517 ms | 2.64 s | 422 ? NOT_ASSESSED |
| Derived 90 degree rotation | derived-rotation.jpg | 1200?1600 | OCR_SUCCESS ? 59.0% ? 3767 ms | 3.89 s | 200 ? NEEDS_REVIEW |

Missing slots are omitted from the collapsed evidence logs unless OCR found an unreadable heading or conflicting candidates. OCR text is transcribed as returned, including errors.

<details>
<summary>Original 1 raw OCR and declaration output</summary>

Category **Packaged Food**. Assessment **NEEDS_REVIEW**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**7452496b28654dbbbbde0fa4e299ac14.jpeg**

````text
Nestlé 55, 1800 Vevey, 2¥nesnie”
ast
SAL.
tll
we
egy
STI STORAGE AD
ylulssToREINA CO
0I,, ORY & HYGIENIC PLACE |?
edu ny
10
CED,
nas PROTECT FR
(OM INSECTS, PESTS &
Lic. No. 1001202100048
TRON” ODOURS
Wh
Ved
a ALB DY
M Naar Sshensn Sts Pt
Enjoy)
fame
“f
N38 Ct chi ot
and inet
fru any
Lic. No, 1020025000451
roximate Values
PY Ganesh Aro Mls Kasra No 18/2044
FOPSHLE
nin’ a LO eT
Lic.No, 1001201100168
See below for:
Ths Hara, Una mactl Pradesh 14301
rte ofall aes
Lic, No, 1092101200040
30-12-00
SSTLEMA
NII pu
WE cj Mb i are PAD. BY:
ce
2)
[Refer eter after Use by and see below)
Mfg, ByeNestlé Inda Limited,
ee
2 minutes in on
8) Vilage
Add Noodles oy
Do Ni os
ndcasonly
Lic, No. 1
abn er Worth is Taluka = 409504 Gal
Tast
0X.
ie wot Hold jor ie
(} be 10. SM, Sta r cm ping Estate
i, Near GIDC office, Sana
iat
yam | 210
poiling water.
cooking. server al.
le No. SaUPIOOOTES
La
ta
en
ah
of 4
Pa
````

- `product_name` ? `"Nestlé 55, 1800 Vevey, 2¥nesnie”"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? 7452496b28654dbbbbde0fa4e299ac14.jpeg ? evidence `"Nestlé 55, 1800 Vevey, 2¥nesnie”"`

Finding references ? LM-PC-R6-1A, LM-PC-R6-1AA, LM-PC-R6-1B, LM-PC-R6-1C, LM-PC-R6-1D-FSSAI, LM-PC-R6-1E, LM-PC-R6-2

</details>

<details>
<summary>Original 2 raw OCR and declaration output</summary>

Category **Packaged Food**. Assessment **NEEDS_REVIEW**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**9a6552ff9ffd46069a9e487c5a4200f9.jpeg**

````text
DER
ad 9,
se a
ed
tm
N CEM ROUE AE Sit to
- A
Lic. No. 1072199900798
Survey Block No. WP Vilage Kod Sand Aomettag yaa
Pik Ped t
a haere
Teh - Har, Ua,
Wo. WSC
e-
ek Tecan 1
Suede
ye
snd see
Wf Rape
i sur 20
“A
swine
wie wih
dems het B-\
Teva fra- UA,
eA WTA Rata ate
‘ral
ner Ov
is0 00
Le
oe |
ss
ire ene Ho
“pe
````

- `product_name` ? `"N CEM ROUE AE Sit to"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? 9a6552ff9ffd46069a9e487c5a4200f9.jpeg ? evidence `"N CEM ROUE AE Sit to"`

Finding references ? LM-PC-R6-1A, LM-PC-R6-1AA, LM-PC-R6-1B, LM-PC-R6-1C, LM-PC-R6-1D-FSSAI, LM-PC-R6-1E, LM-PC-R6-2

</details>

<details>
<summary>Original 3 raw OCR and declaration output</summary>

Category **Packaged Food**. Assessment **NEEDS_REVIEW**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**c45bb55632854660920e466d60c8e8a5.jpeg**

````text
ant
we
oe
. /nstant Noodles with Seasonings
zat, Wheat gluten, Thickeners (508 & 412), Acidity regulators (ott & Sot and Humectant
Moodles; Refined wheat
flour Maida, Palm ot
ed
(sti,
pin--
“TASTEMAKER®:
Mixed Spices (26.2%! |
Pras
wder, Coriander powder, Red cil ponder, Turmeric powder, Garlic powder, Cumin powder
Found
hriseeg v
Sine
Wheat flour (Maida,
POWAY, Fenuare
2)
a,
*k powder, Black pepve
r powde
fed onion powder, Clove powder, Green cardamom powder, Nutmeg powder), Hydrolysed
prt, Reine
lrgen Note: Contaj
Sugar, Starch, Palm 0
i ldized salt, Thickener (508), Acidity ral
(990), Flavour enhancer 635], Col
Der. Parsere
OH"
our (1504), Mineral and Wheat
gluten,
ins Wheat & Nyt, May conan Milk, Oats and Soy.
NUTRITION
INFORMATION
‘ity
(Nu) JPerserr
cpt
i) Plat. A Sect j
Nichha, Udham i
usta
4 veut
ft
uy, WY
wn
WSECONSUMER CRE
“Pack contains 12 serves. I serves )q =
if
Lic, No, 1001
i]
Nas Varktat
wie
© Gane!
Bam
9900s
Per serve contribution to RDA - 13%
nel
le
RT
2co0tg2
NWA, MEW ELH-110001
Zvadded sugar, 13% total fat 264 saturate
di
arbohydrate (9)
4
M7
6) Kibo Nndutrial Are,
anand sare -S]\9) amata.
o(RIRNESTE COM
fat, 5% trans fat and 35% sodium,
Toa Sugars ()
1B
Lic. No. 1Ooy2qi
MN
dot
“* eran i
Brand Owner: °Registered Trademark of
~hdded Sugars ()
ih}
Mu
H] NPO- Nang alanis bea
Aes
etn
5
0
i}
Himachal Pradesh - {14 50),
wie
Societe Des Produits Nestlé S.A, Avenue wl Fal)
LH
it
Lic. No. 1001206200021
Har a, tere
Nestlé 5, 1800 Vevey, Switzerland
RSV \\y gn
oo
nh
2 Noodles
Wn
cn)
Pkd. By: [Refer letter after Lot No. and see ela!
WAfr
6+)
STORE IN A COOL, DRY & HYGIENIC PLACE | 001
0000 Tua
KY Wakson Pharmaceuticals. Ld, Faas
NA Ral
(ICH
CHI
319 20TECT FROM INSECTS, PESTS &
Highway, Surendranagar, Gujarat - 44 (0,
STRO\ ADOURS.
Lic, No, 1001202 1000048
varvetet bye
Enjoy ool!)
noodles (steamed tind
{on ng)
8
M) Wachatoand Sen;
ANAM Nord
and fre
2 VANE of othe
No S18, Ct
byots wd Seees PH BA Sing
Barekhamva
foo
asus and milk
uid Day Anouns ofan
ml Bich, Nath GaGa = UA,
Sal
“Approximate Values
Lic. No. 1002002500451
Pita
mbt
ANEPALAND BHO Ny,
See below for:
Pl Ganesh Ag Ml
mM)
WES, E MOUNTED
Lic No, 10012011000168
eS
Tehsil Harol, Una Hi
imachal
B-f ObMONOTSTG-22
MRP (incl. of all tax
3}
Lic. No. 1092101200040
MFD. - PKD, - USE BY
REPARA
3.D4
OTHER
MFG. BY - Lot No. - PKD. BY:
(Refer letter after Use by and see below)
Ki
00k
pa as in an
Mfg, By: Nestle India Limited,
PA
0 10 Jb mcasional ,
Vilage!
juem
[North] Bichoim Taluka - 409504 Goal.
wad Ne
HOG JOP sing
ui
ts
No.
oi
Se
12025000032
x1
cup) vol
oot
ng eet .
}000783
dvr se a ET
| se
got
be
ae *,
````

- `mrp` ? `""` ? `UNREADABLE` ? `local_regex` ? c45bb55632854660920e466d60c8e8a5.jpeg ? evidence `"MRP"`
- `manufacturer` ? `"Lot No. - PKD. BY"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? c45bb55632854660920e466d60c8e8a5.jpeg ? evidence `"MFG. BY - Lot No. - PKD. BY:"`
- `product_name` ? `". /nstant Noodles with Seasonings"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? c45bb55632854660920e466d60c8e8a5.jpeg ? evidence `". /nstant Noodles with Seasonings"`
- `packer` ? `""` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? image unassigned ? evidence `"Conflicting OCR candidates: (refer letter after use by and see below) | [refer letter after lot no. and see ela!"`

Finding references ? LM-PC-R6-1A, LM-PC-R6-1AA, LM-PC-R6-1B, LM-PC-R6-1C, LM-PC-R6-1D-FSSAI, LM-PC-R6-1E, LM-PC-R6-2

</details>

<details>
<summary>Original 4 raw OCR and declaration output</summary>

Category **Household Products**. Assessment **NOT_ASSESSED**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg**

````text
7G
EAN*
E-
SS 4
RE
ms
oe
ACTION
reer
1:
40m)
ce F
“fh
INto cap
x &
SUITABLE FOR ALL MACH
DETERGENT LIQUID. MADE
QD
ll
B.D. SAWANT MARG, CHAKALA 4
g°%
09106"03482
ll
MANUFACTURING DATE,
KEEP AWAY FROM SUNLIGHT AND
\WVERCARE-QUERY | FEEDBACK
MFG. BY READ CHARACT
tee?
WLFREE: 1800-10-22-221
LIMITED, SURVEY NO-997
ANMK\W760, MUMBAI 400 099,
BUS STO
ANIAMAREQUNILEVER. COM
UNILEVE
P, SILVASSA-396 23
R LIMITED, NH 45
Hindustan,
Drill _—
AE) HINDUSTAN FOODS LIME
AGAR, MANDAL, MAHABUB
NET VOL,
2L
1 “MIRP & (INCL. OF ALL TAX
BO-14-000-03-AAACHI00
ON
SED ON LAB TEST ON SELECT STAIN.
MUM THICKNESS OF THE PACKAGIN
OTHER
>, “BA
© Pkg. Mtri. Mtd. By: Amcor Palej, CPCB
= f :
````

- `net_quantity` ? `""` ? `UNREADABLE` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"NET VOL"`
- `manufacturer` ? `"READ CHARACT"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"MFG. BY READ CHARACT"`
- `consumer_care` ? `""` ? `UNREADABLE` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"FEEDBACK"`
- `product_name` ? `"ACTION"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"ACTION"`

Finding references ? general

</details>

<details>
<summary>Original 5 raw OCR and declaration output</summary>

Category **Household Products**. Assessment **NOT_ASSESSED**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**67fa825754074dc58a88eaaa18e1c053.jpeg**

````text
oie uw k << =
W//)
WS
8 = Nw See
fi) - 3 into tray .
Py: 2" Ost
SA AMATO BY HNDUSTAN UNLEVR og. al
DE IN INDIA. MINtU. NI
Cae as i, AMOHERE, MBA 40009 BET a The :
5.0 SAWANT MARG, 1. SURF EXCE ORE TE MowTiSa We
inpaCTURING DATE. © HUL 2024. L IS A REGISTERED TRADEMy if
cep AWAY FROM SUNLIGHT AND STORE IN A COOL PLACE. CONTAINS ISOTHIAZOLINONES is
urs, BY READ CHARACTER(S) FOLLOWING 0: F) HINDUSTAN upg Wee
LIMITED, SURVEY NO-907, KILWANI ROAD, AMLI VILLAGE, NMR Gugusiy’ A
BUS STOP SILVASSA-396 230, U.T. OF DADRA & NAGAR HAVEL! M) HINDUS
UNILEVER LIMITED, NH 45 A, VADAMANGALAM, PUDUCHERRY - anit” \ fe
AE) HINDUSTAN FOODS LIMITED, SY. NO. 44 & 49, PEDOWPALLY MLL 1c, BALA |
NAGAR, MANDAL, MAHABUB NAGAR (DIST), TELANGANA, PINCODE - 509202. ’ yf
FOR MRP (INCL. OF ALL TAXES), USP #MF{_& B.N.\SEESE. 4
HUL REGN. NO. BO-14-000-03-AAACH1004N-24. d
MINIMUM THICKNESS OF THE PACKAGING IS 191 MICRON. .
“BASED ON LAB TEST ON SELECT STAINS AND FABRICS *; f
© at tr graeme cPROs cE AACA &
7) ‘RS
````

- `mrp` ? `""` ? `UNREADABLE` ? `local_regex` ? 67fa825754074dc58a88eaaa18e1c053.jpeg ? evidence `"MRP"`
- `product_name` ? `"oie uw k << ="` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? 67fa825754074dc58a88eaaa18e1c053.jpeg ? evidence `"oie uw k << ="`

Finding references ? general

</details>

<details>
<summary>Original 6 raw OCR and declaration output</summary>

Category **Household Products**. Assessment **NOT_ASSESSED**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**bb34aa201c1a4c649801bdc66b3aa2a2.jpeg**

````text
ys
ares for
yr
abric
—5
LEA
CAI
RE
act!
om i100
4)
Pour
40m
into P
Was into tray
TL MACH!
ine TYPES.
"es
urraate FOR A
DIA. MKTD. BY HIND
DETERGENT LI
qvID.
ANDHERI (E], MUMBAI 4000
9,
STAN UNILEVER
0. SAWANT MA
AG, CHAKALA
UL 2024.
CEL IS
BEST BEFORE
mn
WANUEATURING DATE.
ARE
Ta
KEEP AWAY FRO!
NL
4 AND STORE IN A COOL PLACE. CONTA ig
Hg
ACK,
MFG. BY READ CHA
RACTER(S) FOLLOWING 0: F) Hp
99
LIMITED, SURVEY NO-90
7, KILWANI ROAD, AML! VILLAGE. gy gua
94,
BUS STOP SILVASSA-396 230, U.T. OF DADRA & NAGAR HWE i mig
igh COM
UNILEVER LIMITED, NH 45 A, VADAMANGALAM, PUDHEHHY-#:
Af)
HINDUSTAN FOODS LIMITED, SY. NO. 44 & 49 AZDAPAL ist
NAGAR, MANDAL,
MAHABUB NAGAR (DIST). TAMA PE: $8.
dL
FOR MRP (NCL. OF ALL TAXES), USP, #MFD. & BES
HUL REGN. NO. BO-14-000-03-AAACHI004N-2
M THICKNESS OF THE PACKAGING IS
"01 MIC
MINIMUI
i)
ON LAB TEST ON SELECT STAINS AND FABRI
‘in
wt, Te meg rad, Oren agg pR-05-000-08-AaGcacsi-!
te!
````

- `mrp` ? `""` ? `UNREADABLE` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"MRP"`
- `manufacturer` ? `"READ CHA"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"MFG. BY READ CHA"`
- `product_name` ? `"ares for"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"ares for"`
- `marketer` ? `"HIND"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"MKTD. BY HIND"`
- `best_before` ? `""` ? `UNREADABLE` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"BEST BEFORE"`

Finding references ? general

</details>

<details>
<summary>Three panels from inspection_4 raw OCR and declaration output</summary>

Category **Household Products**. Assessment **NOT_ASSESSED**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg**

````text
7G
EAN*
E-
SS 4
RE
ms
oe
ACTION
reer
1:
40m)
ce F
“fh
INto cap
x &
SUITABLE FOR ALL MACH
DETERGENT LIQUID. MADE
QD
ll
B.D. SAWANT MARG, CHAKALA 4
g°%
09106"03482
ll
MANUFACTURING DATE,
KEEP AWAY FROM SUNLIGHT AND
\WVERCARE-QUERY | FEEDBACK
MFG. BY READ CHARACT
tee?
WLFREE: 1800-10-22-221
LIMITED, SURVEY NO-997
ANMK\W760, MUMBAI 400 099,
BUS STO
ANIAMAREQUNILEVER. COM
UNILEVE
P, SILVASSA-396 23
R LIMITED, NH 45
Hindustan,
Drill _—
AE) HINDUSTAN FOODS LIME
AGAR, MANDAL, MAHABUB
NET VOL,
2L
1 “MIRP & (INCL. OF ALL TAX
BO-14-000-03-AAACHI00
ON
SED ON LAB TEST ON SELECT STAIN.
MUM THICKNESS OF THE PACKAGIN
OTHER
>, “BA
© Pkg. Mtri. Mtd. By: Amcor Palej, CPCB
= f :
````

**67fa825754074dc58a88eaaa18e1c053.jpeg**

````text
oie uw k << =
W//)
WS
8 = Nw See
fi) - 3 into tray .
Py: 2" Ost
SA AMATO BY HNDUSTAN UNLEVR og. al
DE IN INDIA. MINtU. NI
Cae as i, AMOHERE, MBA 40009 BET a The :
5.0 SAWANT MARG, 1. SURF EXCE ORE TE MowTiSa We
inpaCTURING DATE. © HUL 2024. L IS A REGISTERED TRADEMy if
cep AWAY FROM SUNLIGHT AND STORE IN A COOL PLACE. CONTAINS ISOTHIAZOLINONES is
urs, BY READ CHARACTER(S) FOLLOWING 0: F) HINDUSTAN upg Wee
LIMITED, SURVEY NO-907, KILWANI ROAD, AMLI VILLAGE, NMR Gugusiy’ A
BUS STOP SILVASSA-396 230, U.T. OF DADRA & NAGAR HAVEL! M) HINDUS
UNILEVER LIMITED, NH 45 A, VADAMANGALAM, PUDUCHERRY - anit” \ fe
AE) HINDUSTAN FOODS LIMITED, SY. NO. 44 & 49, PEDOWPALLY MLL 1c, BALA |
NAGAR, MANDAL, MAHABUB NAGAR (DIST), TELANGANA, PINCODE - 509202. ’ yf
FOR MRP (INCL. OF ALL TAXES), USP #MF{_& B.N.\SEESE. 4
HUL REGN. NO. BO-14-000-03-AAACH1004N-24. d
MINIMUM THICKNESS OF THE PACKAGING IS 191 MICRON. .
“BASED ON LAB TEST ON SELECT STAINS AND FABRICS *; f
© at tr graeme cPROs cE AACA &
7) ‘RS
````

**bb34aa201c1a4c649801bdc66b3aa2a2.jpeg**

````text
ys
ares for
yr
abric
—5
LEA
CAI
RE
act!
om i100
4)
Pour
40m
into P
Was into tray
TL MACH!
ine TYPES.
"es
urraate FOR A
DIA. MKTD. BY HIND
DETERGENT LI
qvID.
ANDHERI (E], MUMBAI 4000
9,
STAN UNILEVER
0. SAWANT MA
AG, CHAKALA
UL 2024.
CEL IS
BEST BEFORE
mn
WANUEATURING DATE.
ARE
Ta
KEEP AWAY FRO!
NL
4 AND STORE IN A COOL PLACE. CONTA ig
Hg
ACK,
MFG. BY READ CHA
RACTER(S) FOLLOWING 0: F) Hp
99
LIMITED, SURVEY NO-90
7, KILWANI ROAD, AML! VILLAGE. gy gua
94,
BUS STOP SILVASSA-396 230, U.T. OF DADRA & NAGAR HWE i mig
igh COM
UNILEVER LIMITED, NH 45 A, VADAMANGALAM, PUDHEHHY-#:
Af)
HINDUSTAN FOODS LIMITED, SY. NO. 44 & 49 AZDAPAL ist
NAGAR, MANDAL,
MAHABUB NAGAR (DIST). TAMA PE: $8.
dL
FOR MRP (NCL. OF ALL TAXES), USP, #MFD. & BES
HUL REGN. NO. BO-14-000-03-AAACHI004N-2
M THICKNESS OF THE PACKAGING IS
"01 MIC
MINIMUI
i)
ON LAB TEST ON SELECT STAINS AND FABRI
‘in
wt, Te meg rad, Oren agg pR-05-000-08-AaGcacsi-!
te!
````

- `mrp` ? `""` ? `UNREADABLE` ? `local_regex` ? 67fa825754074dc58a88eaaa18e1c053.jpeg ? evidence `"MRP"`
- `net_quantity` ? `""` ? `UNREADABLE` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"NET VOL"`
- `manufacturer` ? `""` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? image unassigned ? evidence `"Conflicting OCR candidates: read cha | read charact"`
- `consumer_care` ? `""` ? `UNREADABLE` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"FEEDBACK"`
- `product_name` ? `"ACTION"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? 254f6fdd1e4a4f7c8c6a01d2f342db77.jpeg ? evidence `"ACTION"`
- `marketer` ? `"HIND"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"MKTD. BY HIND"`
- `best_before` ? `""` ? `UNREADABLE` ? `local_regex` ? bb34aa201c1a4c649801bdc66b3aa2a2.jpeg ? evidence `"BEST BEFORE"`

Finding references ? general

</details>

<details>
<summary>Derived low resolution raw OCR and declaration output</summary>

Category **Packaged Food**. Assessment **NEEDS_REVIEW**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**derived-low-resolution.jpg**

````text
Wl.
7
p16
1 ORAM a2 arp
Serepp ac We BRP Rhap Negrete ig £7
le Ns
eer
cd
OD ee
Uc te WO
que
un 4
spect eT
meoere tS Se
ween a8. :
eae
SERN te te
oo
Vere
st
Ts
A)
````

- `product_name` ? `"1 ORAM a2 arp"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? derived-low-resolution.jpg ? evidence `"1 ORAM a2 arp"`

Finding references ? LM-PC-R6-1A, LM-PC-R6-1AA, LM-PC-R6-1B, LM-PC-R6-1C, LM-PC-R6-1D-FSSAI, LM-PC-R6-1E, LM-PC-R6-2

</details>

<details>
<summary>Derived blur raw OCR and declaration output</summary>

Category **Packaged Food**. Assessment **NOT_ASSESSED**.
Pipeline note ? No recognizable label text could be extracted from the uploaded photographs. Please upload clearer, well-lit, unblurred packaging images.

**derived-blur.jpg**

Image note ? No recognizable label text found in 'derived-blur.jpg'.

````text
Wet
pig it)
ms ant
````

No declaration values were extracted.

Finding references ? None

</details>

<details>
<summary>Derived 90 degree rotation raw OCR and declaration output</summary>

Category **Packaged Food**. Assessment **NEEDS_REVIEW**.
Pipeline note ? Gemini is not configured. Local extraction was used.

**derived-rotation.jpg**

````text
7 A
TA. ©
ad a,
i.
ed
T)_ CAREY PROUCTS RITE LOT Saft Ho aie
Survey Black No. MOP age hd Sad Aetna oo
Lic. No. 1072199000798
1,
Wy SU EATBPREE, Pat
Ms
WC
re
Har a, Tapani
aan
q (WN
and see
fDi
iia
ix. Wo.
agg r01 20008
NA
awninetl
ini Ny
ata Gea - UV
Anse \Mh 8 Sune
SUN a te
ner ov
pe OP
5
~s. e
i ee on
“gt
````

- `product_name` ? `"T)_ CAREY PROUCTS RITE LOT Saft Ho aie"` ? `NEEDS_MANUAL_REVIEW` ? `local_regex` ? derived-rotation.jpg ? evidence `"T)_ CAREY PROUCTS RITE LOT Saft Ho aie"`

Finding references ? LM-PC-R6-1A, LM-PC-R6-1AA, LM-PC-R6-1B, LM-PC-R6-1C, LM-PC-R6-1D-FSSAI, LM-PC-R6-1E, LM-PC-R6-2

</details>


## 6. AI Extraction Results

The workspace supplied a nonempty Gemini setting. A single SDK model-metadata probe using that configuration failed with a connection error. Credential validity and live generation remain unverified. No key or service response body was logged and no uploaded photo or OCR text was sent for that probe.

The real-image and browser runs deliberately used the unconfigured-key path in the isolated Flask environment. The results displayed the configuration warning and used local extraction. The automated suite exercised the missing-key path, mocked an invalid credential, and checked that a different numeric value cannot pass by quoting a legitimate MRP line. The SDK uses a 12-second request timeout with one attempt, then local extraction after a failure. Validated AI candidates still require review.

Tests verify MRP, labelled net quantity, product-name provenance, roles, manufacturing date, packaging date, expiry, best-before, consumer-care evidence, country of origin, and batch-number patterns to the extent specified by the fixtures. Phone/email and manufacturer text may be partial. Complete address segmentation, conflicting language variants and complex date or batch syntax remain limited.

## 7. Compliance Engine Results

The engine runs seven preliminary checks for Packaged Food. Cosmetics, Household Products, Electronics, Imported Products and Other Packaged Commodities retain NOT_ASSESSED. The application has no structured proof that a food pack is in scope, exempt or imported, or that photographs cover every required panel. As a result, even a well-formed candidate is a review finding. Manual corrections retain traceable values and notes. A reviewer can record a reason for marking a declaration not applicable.

| Rule identifier | Check and scope |
| --- | --- |
| LM-PC-R6-1A | Candidate manufacturer, packer or importer information. Completeness of roles and address require review. |
| LM-PC-R6-1AA | Country-of-origin candidate. Import status must be established before making a determination. |
| LM-PC-R6-1B | Candidate common or generic name. Inspection metadata alone cannot confirm the printed declaration. |
| LM-PC-R6-1C | Candidate net quantity and recognizable unit. OCR does not establish physical quantity, unit presentation, or complete label coverage. |
| LM-PC-R6-1D-FSSAI | Food date evidence. Manufacture or packing, expiry or use by, and best-before fields are captured separately where readable. No legal date verdict is inferred from a single string. |
| LM-PC-R6-1E | Candidate retail price, with manual review of the printed digits and declaration. |
| LM-PC-R6-2 | Candidate complaint contact details. Name, address and full contact requirements are not satisfied by a phone or email match alone. |

Rule 26(a) is surfaced as a possible small-pack issue for human review. The engine does not infer exemption from size. Tobacco and pan masala exclusions matter, and food-specific labeling obligations must be considered separately. The underlying legal source review covered the Act, the Rule 6 declaration families, the food date framework, and selected relevant amendments. It was not an exhaustive regulatory applicability review. LabelGuard AI provides preliminary inspection assistance. [India Code, Legal Metrology Act section 18](https://upload.indiacode.nic.in/view-casepdf?id=AC_CEN_21_44_00007_201001_1517807327712&type=act#page=10) · [Department of Consumer Affairs, packaged commodity rules and amendments](https://consumeraffairs.gov.in/pages/legal-metrology-act/) · [Department of Consumer Affairs, Rule 6 advisory](https://consumeraffairs.gov.in/public/upload/admin/cmsfiles/whatsnews/Declaration_of_mandatory_information_on_the_outer_retail_package_-_reg._whatsnews.pdf#page=1) · [FSSAI Labelling and Display Regulations](https://fssai.gov.in/upload/uploadfiles/files/Comp_Labelling%20Display_Version%20VIII_09_09_2025.pdf) · [FSSAI amendment index](https://www.fssai.gov.in/food-law/regulations/amendments/labelling-display) · [Gazette, Rule 26 pan masala amendment](https://consumeraffairs.gov.in/public/upload/files/2nd%20PCR%20Pan%20Masala_1764736734.pdf#page=2)

## 8. Database Results

Both Alembic revisions were applied to fresh temporary SQLite databases. The head was `8fc65b40dc19`. `flask db check` found no new upgrade operations. Read-only checks returned `integrity_check = ok` and an empty `foreign_key_check`. The ORM tests covered record retrieval after two application instances, the product CRUD path, workspace isolation, report persistence, and repeat inspection processing. No migrations were applied to the development database. MySQL remains **NOT TESTED**.

During pre-fix and intermediate suite runs, the pre-existing persistence test inserted four `Persisted Tea Pack` test products into the development database, IDs **14, 15, 16, and 17**. Other records with that test name predate this audit. The development database still has six inspections, 18 image records, 42 declaration records, 36 findings and zero report records, matching the read-only inventory. Its integrity and foreign-key checks passed. The final fixed suite preserved the development database digest `33b98fbabe0348e65c425276d33f543a4b1bb815bf03a86cbbfdfc1ed6b1df5e`. The original file digest changed during the audit and the four added product rows were left in place. No upload was modified or deleted.

## 9. Security Results

- Uploads are bounded by request size, image count and decoded pixel count. Content must decode and match its supported extension. Saved files use UUID names and image reads are confined to the owning inspection directory.
- API inputs now reject invalid shapes and types. Database and processing errors use bounded client messages, and error handling avoids returning SDK exception details. CORS preflight permitted the configured Vite origin and omitted permission for an unlisted origin. SQLAlchemy queries reviewed used ORM-bound values.
- The local workspace has no login by design. The default Flask runner now listens on loopback with debug disabled. Any deployment exposing the workspace to others remains outside the verified scope.
- `pip check` found consistent installed dependencies. Live `npm audit --json` could not reach the registry advisory endpoint. The offline output cannot establish current vulnerability status. Python vulnerability scanning was unavailable. No vulnerability reproduction or offensive testing was performed.

## 10. Automated Testing Results

| Command | Outcome |
| --- | --- |
| `python -m pytest -p no:cacheprovider --basetemp .audit-pytest-baseline` from `backend` with its venv | Baseline 22 passed, 0 failed, 0 skipped. The persistence test isolation defect affected this run. |
| `python -m pytest -q -p no:cacheprovider --basetemp .audit-pytest-red app/tests/test_audit_regressions.py` | 11 new regressions failed on the original code. |
| `python -m pytest -q -p no:cacheprovider --basetemp .audit-pytest-verified-final` | Final 41 passed, 0 failed, 0 skipped, no warning summary. Development DB checksum matched before and after. |
| `npm.cmd run lint -- --format json` | 32 files, 0 diagnostics. |
| `npm.cmd run build -- --outDir .audit-runtime/dist --emptyOutDir` | HTML, JS, CSS and static assets emitted and inspected on disk. Vite reported one warning for the bundle exceeding 500 kB. |
| `python -m flask --app run db upgrade` and `python -m flask --app run db check` | Clean SQLite upgrade to the two-revision head and schema comparison passed. |
| `python -m pip check` | No broken installed requirements. |
| `npm.cmd audit --json` | Registry request failed. |

`package.json` has no frontend test command. Chromium verification was run separately through the DevTools Protocol against the running Flask and Vite services.

## 11. End-to-End Testing

Browser coverage included the landing FAQ, dashboard, new inspection, processing progress, results, evidence images, manual correction, history search, reports, product details, analytics, and workspace profile save and reload. The core workflow reached the regular entry points and exercised multipart upload (201), async processing (202), result polling (200), original evidence retrieval (200), manual correction (200), PDF generation (201) and download (200). Empty selection was rejected by the browser before upload. No browser JavaScript exception, console error or console warning was captured in the final run. An unlisted-origin request did not receive CORS permission. A 390-pixel new-inspection viewport had no document-wide horizontal overflow.

The downloaded `RPT-20261208-D58885.pdf` was opened and all three pages were inspected via the Windows PDF renderer. Its inspection ID, UTC timestamp, correction note and rendered ₹ value matched the browser record. Rule references, status, evidence captions and disclaimer were visible. A long finding continued across a page break and caused an extra table header on the first page. The final test SQLite database had 12 inspections, 18 image records with 18 readable file paths, 165 declaration records, 53 findings and two report records.

The core browser flow used real uploaded photos. `₹180.00` was a deliberate test-only manual entry in the isolated workspace and is not a verified printed price. Browser checks covered selected controls and routes. They did not exhaust every dropdown, keyboard focus sequence, responsive state, or native file-picker and print-dialog operation.

## 12. Remaining Issues

- **PARTIAL** — Curvature, glare, dense panels, rotation and low resolution still prevent reliable price, quantity, date and contact recovery. No natural deliberately blurred specimen or clean flat original was found in the available photo set. The synthetic high-resolution OCR test supplies a controlled clear sample.
- **PARTIAL** — Retail applicability, exemptions, visual placement, type size, complete physical package coverage, and full food-label requirements need human review. Historical saved decisions and PDF files are retained as recorded. Seed reference changes apply to newly seeded rule rows.
- **PARTIAL** — One local Python process owns its OCR job registry. Multi-worker or multi-process scheduling, recovery and load behavior remain unverified. Synchronous OCR still occupies its request worker.
- **NOT TESTED** — Live Gemini generation, real rate limits, MySQL, a physical camera, assistive technology, print-dialog behavior and a full dependency vulnerability scan.
- **PARTIAL** — The Vite build exceeds its single-chunk warning threshold. Demo constants and old setup documentation still warrant a maintenance pass.
- **FAIL** — The original development DB is no longer byte-for-byte identical to its initial snapshot because four test product rows were added before the isolation fix. The issue no longer reproduces in the fixed suite.

## 13. Modified Files

| Files | Change |
| --- | --- |
| `backend/.env.example`, `backend/run.py`, `backend/app/config/__init__.py`, `backend/app/__init__.py` | Local host and debug defaults, test isolation overrides, and structured API error handling. |
| `backend/app/routes/inspections.py`, `products.py`, `settings.py`, `reports.py` under the same routes directory | Mutation validation, pagination and error handling. |
| `backend/app/models/inspection.py` | Additive per-image OCR outcome serialization. |
| `backend/app/utils/validators.py` | Request fields, decoded image validation and upload limits. |
| `backend/app/services/image_service.py`, `image_preprocessing.py`, `ocr_service.py` | File handling, resize and deskew, bounded OCR and retry evidence. |
| `backend/app/services/extraction_service.py`, `compliance_service.py`, `inspection_service.py` | Grounded candidates, applicability and review, job and transaction fixes. |
| `backend/app/services/report_service.py`, `workspace_service.py`, `backend/app/seed/seed_rules.py` | PDF robustness, workspace initialization and rule references. |
| `backend/app/tests/conftest.py`, `test_ocr.py`, `test_reports.py`, `test_workspace.py` under the same tests directory | Explicit test storage, SDK mock and meaningful report/persistence assertions. |
| `backend/app/tests/test_audit_regressions.py` | Added focused regressions for the issues reproduced in the audit. |
| `src/services/api.js`, `src/context/AppContext.jsx`, `src/components/UploadZone.jsx`, `src/components/StatusBadge.jsx` | Request handling, preview cleanup, upload and camera bounds, and status labels. |
| `src/pages/NewInspection.jsx`, `InspectionProcessing.jsx`, `InspectionResults.jsx`, `Settings.jsx`, `LandingPage.jsx` under the same pages directory | Preview lifecycle, accurate UI text and settings hydration. |
| `CODEX_AUDIT_REPORT.md` | Added this audit report. |

No source files or migration files were deleted. Tests used a separate build output directory.

## 14. Final Project Health

| Area | Verdict |
| --- | --- |
| Local Flask/Vite workflow, SQLite migrations and persistence | **PASS** |
| Backend tests, frontend lint and production build | **PASS** |
| Browser upload, processing, correction, history and PDF download | **PASS** |
| Real-image declaration recovery and legal applicability | **PARTIAL** |
| Current registry-based dependency vulnerability assessment | **NOT TESTED** |
| Live Gemini generation and MySQL | **NOT TESTED** |
| Original development database byte-for-byte preservation | **FAIL** |
| Original uploaded image preservation | **PASS** |
| Overall project | **PARTIAL** |
