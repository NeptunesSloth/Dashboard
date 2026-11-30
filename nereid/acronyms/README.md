# CompTIA acronym lists

Each CompTIA exam objectives document ends with an acronym list, and says candidates should "attain a working
knowledge of all listed acronyms". These files are those lists, **CompTIA's, with the acronyms and the spelled-out
forms exactly as printed** (spelling, capitals, hyphens and order kept; one stray control character in the A+ Core 1
NAT line removed; misprints kept, see below). They are used by the acronym drill (`nereid/tables.py`): practice only, nothing scheduled.

| File | Exam | Document | Entries |
|---|---|---|---|
| `security-plus.tsv` | Security+ SY0-801 (V8) | CompTIA Security+ SY0-801 Exam Objectives, Document Version 2.0, Copyright 2025 | 106 |
| `network-plus.tsv` | Network+ N10-009 (V9) | CompTIA Network+ N10-009 Exam Objectives, Document Version 6.0, Copyright 2023, printed 11563-Dec2024 | 199 |
| `a-plus-core1.tsv` | A+ Core 1 220-1201 (V15) | CompTIA A+ 220-1201 Exam Objectives, Document Version 4.0, Copyright 2024, printed 11273-May2024 | 200 |
| `a-plus-core2.tsv` | A+ Core 2 220-1202 (V15) | CompTIA A+ 220-1202 Exam Objectives, Document Version 4.0, Copyright 2024, printed 11273-May2024 | 200 |
| `cysa-plus.tsv` | CySA+ CS0-004 (V4) | CompTIA CySA+ CS0-004 Exam Objectives, Document Version 2.0, Copyright 2025 | 81 |

**Where they came from** (30 November 2026): the PDFs CompTIA serves from its content store,
`lecbyo.files.cmp.optimizely.com/download/<id>`, linked from comptia.org's certification pages ("Preview the full
Security+ V8 exam objectives", the A+ V15 pages' objectives links, the Japanese CySA+ V4 page; the Network+ file
is the same store's N10-009 document). The PDFs themselves are not kept in this repository.

**How they were checked**: transcribed by script from `pdftotext -layout`, every row read by eye, then checked a
second time against each PDF through a different extractor (pypdf), and a third time by a reviewer from the word
positions pdfminer gives (pdfplumber), byte-identical: every acronym and spelled-out form found as
printed, no line of the list unaccounted for, no duplicate acronym, the count above. `tests/test_tables_acronyms.py`
holds the shape (counts, no duplicates, no empty side, ASCII acronyms).

**The .tsv files are the record of the source and stay exactly as printed, misprints included.** Nothing in them
is ever edited to correct an entry. What the drill teaches beside them is in two files:

- `corrections.yaml`: entries that are plainly a misprint of a term with one established form (A+ "Network Access
  Translation" for NAT, CySA+ "Anonymous System Number" for ASN, Network+ `TACAS+`, A+ Core 1 `XXS`). The drill asks
  and shows the established form, names its source (an RFC, a standards body, the technology's vendor, or the
  objectives' own text), accepts the printed form too, and says "CompTIA's list prints: ..." so the entry is
  recognised on the objectives. An acronym corrected in one list is taught the same way in every list that has it.
- `index.yaml` `notes`: entries kept as printed because the print is CompTIA's own choice among accepted forms or
  another real meaning (CySA+ DNS "Domain Name Service", Network+ LC "Local Connector", A+ Core 1 SPICE). The print
  is the answer, the other form is accepted, and the note is shown with it.

Only what is certain is corrected; anything uncertain stays as printed with both forms accepted. Cisco and ISC2
publish no such list, so there is none for CCNA, CC or CISSP.

**Line endings**: the files are read as UTF-8 with or without a byte-order mark and with any line endings, so a
copy saved by a Windows editor still loads.

Format: UTF-8, one entry per line, `ACRONYM<TAB>Spelled-out form`, in the document's order.
