import process from 'node:process';import {stop} from 'host:process07';
process.env.LATE_COERCION={toString(){process.env.BEFORE_COERCION='kept';stop();return 'must not be accepted';}};
