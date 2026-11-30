# Spreadsheet readers

Vendored browser distributions, served by this application (no third-party CDN at runtime):

- ExcelJS 4.4.0: `exceljs/dist/exceljs.min.js`, MIT license in `exceljs.LICENSE`.
- fflate 0.8.2: `fflate/umd/index.js`, MIT license in `fflate.LICENSE`; strips drawing/media parts from the in-memory workbook before parsing cell data.
- Papa Parse 5.5.3: `papaparse/papaparse.min.js`, MIT license in `papaparse.LICENSE`.

Source: versioned package tarballs from https://registry.npmjs.org/. Each tarball's SHA-512 integrity was verified against its npm registry metadata before extracting the distribution and license. These libraries are used by `ptp-spreadsheet-worker.js` to read files locally without uploading them to Vercel.
