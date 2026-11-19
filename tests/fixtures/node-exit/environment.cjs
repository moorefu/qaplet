for(const key of ['NODE_OPTIONS','NODE_PATH','NODE_EXTRA_CA_CERTS','NODE_ICU_DATA'])if(process.env[key]!==undefined)throw Error('inherited Node control input '+key);
