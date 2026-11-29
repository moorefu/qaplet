// SPDX-License-Identifier: MIT
import { observe } from 'host:clack';
import { launch } from './entry.mjs';

await launch(observe);
