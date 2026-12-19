// SPDX-License-Identifier: MIT
import {EventSource} from 'eventsource';
import process from 'node:process';

const url = 'http://127.0.0.1:' + process.argv[2] + '/';
const events = new EventSource(url);
const data = [];
events.onmessage = event => {
  data.push(event.data);
  if (data.length === 4) {
    events.close();
    console.log(data.join(','));
  }
};
events.onerror = event => {
  events.close();
  throw new Error('EventSource failed ' + event.message);
};
