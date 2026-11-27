import result from '#codec:v1';
import subpath from 'encoded/a:b';
if (result !== 42 || subpath !== 42) throw Error('colon in imports or package subpath');
