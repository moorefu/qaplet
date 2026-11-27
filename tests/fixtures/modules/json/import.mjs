import data from './data.json' with {type:'json'}; if (data.value !== 42) throw new Error('wrong JSON');
