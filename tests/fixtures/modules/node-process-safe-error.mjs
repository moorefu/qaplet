import process from 'node:process';
import {unsafe} from 'host:process07';
const target=new Error('bounded diagnostic');
Object.defineProperty(target,'message',{get(){unsafe();throw new Error('diagnostic getter');}});
const error=new Proxy(target,{get(){unsafe();throw new Error('diagnostic proxy');}});
process.env.PAYLOAD={toString(){throw error;}};
