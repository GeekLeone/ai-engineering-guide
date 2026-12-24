import {zipSync} from 'fflate';
import fs from 'node:fs';
const inputs={};
for(const name of fs.readdirSync('examples'))if(/^(chP?\d+\.py|ch\d+_live\.py|rec\d+\.json|vec\d+\.json|outP?\d+\.txt|requirements\.txt|test_samples\.py|README\.md)$/.test(name))inputs[name]=fs.readFileSync('examples/'+name);
for(const name of fs.readdirSync('examples/skills'))inputs['skills/'+name+'/SKILL.md']=fs.readFileSync('examples/skills/'+name+'/SKILL.md');
fs.writeFileSync('public/labs.zip',zipSync(inputs));
