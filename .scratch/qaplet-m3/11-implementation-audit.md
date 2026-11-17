# Ticket 11 implementation audit notes for root coordination

These are implementation observations, not independent Standards/Spec reviews
or acceptance. Product source remains fixed at `298614c` while root assesses the
notes. Keep these separate from any later independent-axis report.

1. `missing()` builds requireStack by traversing user-writable module.parent,
   bounded by configured module_count, without an inner execution check. A
   package-only public C probe with module_count 10,000,000, heap 256 MiB, active
   timeout 20 ms and a parent self-cycle returned DEADLINE_EXCEEDED after
   426.127 ms; a Host mark proves the case body was entered. Source, fixture,
   compile logs and raw output are main `out/qaplet-m3/11-parent-cycle-probe.c`,
   `11-parent-cycle.cjs`, `11-parent-cycle-compile.*.log`, and
   `11-parent-cycle.*.log`. It reports the right eventual code, but still has a
   long input-driven native scan analogous to the already corrected children
   scan. A periodic execution check is recommended; this observation does not
   claim a general hard native-call timeout.
2. Static inspection only: `close_source()` moves failed-close ownership from
   native_handles to native_uncertain_handles, but `source_handle()` checks only
   native_handles when reserving another source fd. Repeated caught close
   failures may therefore stop counting uncertain ownership toward the shared
   handle quota. No controlled fclose failure probe was run, and no successful
   cleanup/retirement claim is made for that path. Conservative admission should
   include uncertain ownership if root confirms this interpretation.

No source change after the frozen298 supplier was made for these observations.
The passing receipts in `validation-11.md` do not resolve these audit notes.
