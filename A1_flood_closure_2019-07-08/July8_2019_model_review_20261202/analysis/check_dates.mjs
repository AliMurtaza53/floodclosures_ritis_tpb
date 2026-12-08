import {createRequire} from 'node:module';import {pathToFileURL} from 'node:url';
const req=createRequire('C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/runtime.cjs');
const {Workbook,SpreadsheetFile}=await import(pathToFileURL(req.resolve('@oai/artifact-tool')).href);
const w=Workbook.create(),s=w.worksheets.add('dates');
s.getRange('A3:A4').setNumberFormat('@');
s.getRange('A1:A4').values=[['2019-07-08T13:55:27-04:00'],["'2019-07-08T13:55:27-04:00"],['2019-07-08T13:55:27-04:00'],["'2019-07-08T13:55:27-04:00"]];
await (await SpreadsheetFile.exportXlsx(w)).save('C:/Users/akothaw/Desktop/Projects/TPB_share_Dec/July8_2019_model_review_20261202/analysis/date_check.xlsx');
