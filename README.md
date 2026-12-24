# Avigilon Simulator RTSP Streamer and Access

This allows you to create video loops to stream into Avigilon Unity or Alta and trigger optically isolated card reads to Unity Access and Alta Access at specific timestamps in the video.

## Hosted Interactive Documentation (Zero Install / Zero Local Server)

Browse End-User Wiring Guides, Interactive Block Diagrams, and Exhaustive Developer Documentation via GitHub Pages:
**[https://dva-moto.github.io/avigilon-rtsp-access-sim/](https://dva-moto.github.io/avigilon-rtsp-access-sim/)**

**Windows Installer (`v1.0.0`):** **[Download AvigilonSimulator-Setup.exe](https://github.com/DVA-MOTO/avigilon-rtsp-access-sim/releases/tag/v1.0.0)**

## Goals

- Allow for demo and testing of video and access control.

## Parts Needed

- **Unity or Alta video and access software and hardware** (`MP1501` / `OP-CR-SDC`)
- **Raspberry Pi Pico:** https://a.co/d/08L9R5Rc — Amazon Search: `Raspberry Pi Pico Microcontroller Development Board Based on Raspberry Pi RP2040 Chip,Dual-Core ARM Cortex M0+ Processor With Pre-Soldered Header`
- **Expansion Board:** https://a.co/d/0j8fKHdo — Amazon Search: `GeeekPi Screw Terminal Expansion Board for Raspberry Pi Pico/Pico W, Screw Terminal Block Breakout Module Board with LED`
- **Isolation Board:** https://a.co/d/01OztO2h — Amazon Search: `Optocoupler Isolation Board, 8CH Optocoupler Isolation Module DC 3.3V 5V 8-Channel PNP NPN Low High Level Output Signal Converter`

![Bench Hardware Setup](assets/hardware-wiring-bench.jpg)

## Dual-Panel Isolated Wiegand Wiring (6-Conductor Cable)

~~~text
Pico 3V3 > Octo COM (top)
Pico GP2 (Reader 1 D0) > Octo O1 (IN 01) AND jumper to Octo O3 (IN 03)
Pico GP3 (Reader 1 D1) > Octo O2 (IN 02) AND jumper to Octo O4 (IN 04)
Pico VBUS > Disconnected (leave empty)
Pico GND > Disconnected (leave empty)

Octo VCC (bottom) > Disconnected (leave empty)
Octo GND (bottom) > Unity Access Reader Ground [Black Wire]
Octo OUT 01 (bottom) > Unity Access D0 [Green Wire]
Octo OUT 02 (bottom) > Unity Access D1 [White Wire]
Unity Access VO / +12V [Red Wire] > Disconnected (leave empty & tape off)
Unity Access LED / Buzzer [Brown & Blue Wires] > Disconnected (leave empty)

Octo GND (bottom) > Alta Access Reader Ground [Black Wire]
Octo OUT 03 (bottom) > Alta Access D0 [Green Wire]
Octo OUT 04 (bottom) > Alta Access D1 [White Wire]
Alta Access +12V [Red Wire] > Disconnected (leave empty & tape off)
Alta Access LED / Buzzer [Brown & Blue Wires] > Disconnected (leave empty)
~~~

## Known Issues

- Leave the Target access panel set to default setting (`1501 Reader 1`). Only one Wiegand target is currently active.
- May be resource-intensive depending on uploaded clips and quantity being streamed.