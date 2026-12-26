# How data gets to the screen, and how fast

Status (version 1.1), measured on one keyboard on 2026-12-25: **6.7 MB in 113 s, 60 KB/s, one frame of 15,000 repeated [HW]** (before: 157 s; version 1.0: about 10 KB/s), and a new screen firmware in 21 s, **[HW]**.
"Calculated" comes from the simulation below.

**What the first real uploads showed:**
- **Every write failed, "flash write failed".** The boot ROM hands a page to the flash as one write order and holds back only interrupts of priority 0x20 and lower; the one that receives from the
  keyboard has priority 0. With pieces sent ahead it comes in the middle of nearly every copy, ends the order, and the rest of the page stays empty. (Probably also why about one piece in 2 to 3 MB
  had to be written again before.) `flash_put` in `screen.c` copies with interrupts off, about 45 us [calculated] of the 87 us the receive buffer can bridge. **[HW]**
- **A piece was lost at nearly every new per cent.** The screen answered, then drew the progress (about 30 ms), and the next two pieces came in meanwhile: more than its ring of 512 bytes holds.
  It draws first and answers then (`UP_SHOW`, `oza_upload.h`). **[HW]**
- **After one lost piece the rest went at an eighth of the speed.** The app waited 3.0 s, and after 3 s of silence both ends go back to 115200 baud: 263 s for 6.7 MB. It now waits 1.5 s at most, and sets
  the fast speed again if it was lost all the same. **[tested in simulation]**
- The app takes the older way after a refused write. **[HW]**

## Where the time went
PC, USB reports of 32 bytes, keyboard, serial line at 921600 baud, screen module, flash. For one piece of 448 bytes (458 with its frame):

| Part | Time | |
|---|---|---|
| 20 USB reports, each written and waited for alone | 40 ms | measured: 10 KB/s |
| Serial line | 5 ms | calculated; at most 88 KB/s |
| Flash: pages, and erasing 64 KB shared over its pieces | 2 to 3 ms | estimated |

## What changed
1. **The app hands all 20 reports to Windows at once** (`Transport.write_many`). Works with every keyboard firmware.
2. **One answer for a frame, not 20** (raw HID report type 6 in `zd_screen_hid.c`, `QUIET` in `oza.py`). A piece that is missing or damaged makes the last one "refused",
   and the frame is sent again. The computer asks the keyboard's raw HID channel every 125 us, and the keyboard has room for two frames.
3. **Two frames on their way** (`_send_window`). The screen answers with the place it has reached, so a lost one shows at the next. The second frame waits in the screen's
   receive ring while the first is stored or a page is drawn (`RX_HOLD`, `rx_ring.h`). Only for screens that answer order 13.
4. **A new screen firmware is sent only where it is new** (`fwup.plan`). The screen gives CRC-32 sums of what it runs (0x63 n = 13) and copies the pieces that are in the new
   version too, also those that have moved (n = 14). The whole new version still has to match its CRC-32 before anything is installed; if it does not, everything is sent.
5. **Every report is scrambled** (see "The connection that stopped").

Each of these has the older way behind it, chosen by itself: an older keyboard refuses types 6 and 7, an older screen answers "bad request" to n = 13, and after four troubles in
a row the upload goes on the slow way from where it is.

## Erasing no longer stops the line **[HW]**
Every 64 KB the screen erases a block, 0.25 s [measured], and with two frames on their way the line stood still meanwhile: 26 of the 113 s. The receive interrupt works
through an erase, only its ring of 512 bytes was too small. During an upload the ring now lies in the PSRAM (32 KB at 0x221A0000), which has its own controller and does
not care what the flash does. `rxq_move` in `rx_ring.h` moves it there before the answer to `begin`, and back when no upload runs and what waits fits again. The app asks for its size (0x63 n = 15) and
sends up to 64 frames ahead (`frames_ahead`); the answers still give the place the screen has reached, so after a lost frame it goes on from there. If that does not work, two frames, then the slow way.
An older screen, or one whose PSRAM does not work, gets two as before. **Measured** on one keyboard, 2026-12-26: the same theme of 8.0 MB in 105 s, 78 KB/s (136 s before), no block written twice.

## Through the module's boot ROM **[HW]**, faults in simulation
The way from 1.0, from the maker's firmware, and after a write that broke off (`screenflash.py`). The line stays at the boot ROM's 115200 baud.
- The pieces of a page go to the keyboard in one go, and the next page while the one before is on its way to the module. Reading fetches in one go too, also for the full backup.
- A written block is compared with the module's own MD5 and not read back. If it is not right it is written the plain way and read back; after three such blocks all are.
- Before the header the whole image is compared once more, untouched blocks too. The header itself is always read back.
- The data is scrambled (HID 0x2C sub 14), as in an upload: a connection that stops here would leave the screen dark. Older keyboards take it as it is, as before.
- What was saved before is saved now: the maker's whole flash, and the radio words when no backup on the PC has them.

**Measured** on one keyboard, 2026-12-26, a screen that restarts by itself: 192 KB read in 24 s, 348 blocks (1.4 MB) written in 196 s, everything compared in 18 s; 236 s in all. Not measured: a screen
with 1.0 or the maker's firmware on it, and the full backup.

| 1.0 to 1.1, 636 KB, simulated with the cable's measured delay | before 273 s | now 130 s |
|---|---|---|

## The connection that stopped, and why
Now and then an upload stopped, and the app reached nothing on the keyboard until its cable was pulled. The keys went on working.

- **What happens:** one report is damaged on the cable three times in a row. Windows then ends the write with error 31 and sends nothing more on this channel, whoever opens it.
  The keyboard's side stays open and ready, and the control channel goes on working.
- **Why:** the data itself. Reports with a long run of 1-bits (such as `FC FD FE FF 00 01 02`) failed after 3,000 to 24,000 reports, in every way of sending; the very same bytes XORed with
  a fixed value did not fail in about 13,000 each, and 64,000 masked or random reports in a minute went through. 200,000 reports from the keyboard alone were fine too. [measured on one
  keyboard, one cable, one PC; what exactly in the hardware is sensitive to it is not known]
- **A fixed mask was not enough.** At first every byte was XORed with one of four values. A theme with much of one colour (E5 69) then stopped at both tries: under the first mask, 5A, that colour
  becomes `bf 33 bf 33 ..`. Repeating its 157 worst reports (37 of them with that row) stopped the channel 5 times in 63,000, every time in one with that row: about 1 in 3,000 of those. That theme has 325 reports with the row,
  two others none. The same colour under all 256 masks: 4 stops, all under the two that give this row (5A, D6), about 1 in 600; 240 masks passed 274,000 times and the other 14 about 17,000 times.
  So it is single rows of bytes, not how many 1-bits there are, and any fixed mask only moves it to another colour. [measured, 2026-12-26]
- **What was done:** report types 6 and 7 are scrambled with a sequence that depends on a seed in the report and on the place in the frame (`zd_scramble.h`, `oza.scramble`), and the app takes another seed for
  every frame, so nothing repeats. 418,000 such reports of that colour, of the older bad row and of all 0 and all 1 went through without a stop. [measured with
  reports the keyboard throws away]
  With the new keyboard firmware the theme that had stopped twice (7.7 MB) arrived at the first try, 99 s, 78 KB/s, and its 325 bad pieces alone, sent 342,000 times with changing seeds, never stopped. [measured, 2026-12-26]
- **If it happens all the same:** the app asks the keyboard over the control channel to restart (about 2 seconds) and starts the upload over. Only if that does not work it asks for the cable.

## Times

| | Before | Calculated | New app, older firmware |
|---|---|---|---|
| Theme of 2 MB | 199 s measured | 28 s (slow flash: 51 s) | 111 s calculated |
| Theme of 6.7 MB | 157 s measured (test version, one piece at a time) | 113 s **measured** | 156 s measured |
| Theme of 3.7 MB | | | 87 s measured |
| Screen firmware of 636 KB while it runs, usual change | 69 s measured | 10 to 14 s; 21 s **measured** | 40 s calculated |

## Measuring on the keyboard
`python tools/transfer_speed.py link` stores nothing; `theme FILE.ozt` is a real upload; `--old` sends as before, to compare. Close the app first. `link` alone misleads: a screen that is idle takes
60 to 70 ms for any answer, and during an upload it is not idle.

## The simulation
`pc-app/tests/linksim` compiles the keyboard's and the screen's own files for the PC, with a made-up USB cable, serial line and flash, and runs the app's code against them.
`test_link_sim.py` loses, damages and doubles reports and bytes, damages the data pattern above every time, stops the channel, and mixes old and new firmware.
The copy into place is cut at every step in `firmware/screen/app/test/fwup_host.c`.

## Not done
- **The boot ROM's faster serial speed.** Never tried on the module. It is what limits the way through the boot ROM now.
- **Serial line above 921600.** It is the limit now. 1.5 Mbaud would give about 140 KB/s, but flash then limits, and the keyboard would need DMA to send.
- **Compressed themes on the way** (about half the bytes). Needs an unpacker in the screen's full memory.
- **Skipping what is the same in a theme.** Little gain: another theme is 91% new.
