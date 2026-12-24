import {zipSync} from 'fflate';
import fs from 'node:fs';
const inputs={};
for(const name of fs.readdirSync('examples'))if(/^(chP?\d+\.py|outP?\d+\.txt|requirements\.txt|test_samples\.py|README\.md)$/.test(name))inputs[name]=fs.readFileSync('examples/'+name);
fs.writeFileSync('public/labs.zip',zipSync(inputs));
