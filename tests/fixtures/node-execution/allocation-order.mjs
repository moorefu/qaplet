/* SPDX-License-Identifier: MIT */
import { compete, mark } from 'host:execution';

try {
  compete();
} catch {
  mark();
}
mark();
