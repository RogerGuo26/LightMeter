#!/usr/bin/env python3
"""Sensitivity examples only. Replace the assumptions with measured traces."""
from math import exp

# Held-page maxima from tests/test_control.c. Full 15-column absolute screen
# assumes 3.3 V, shorted LEDs, ideal switches and nominal resistors.
print('Assumed Vf (V), per pixel (mA), peak 12 (mA), average 53/7 (mA)')
for vf in [1.50,1.65,1.85]:
    ma = (3.0-vf)/2.2
    print(vf, *(round(x,3) for x in [ma,12*ma,53*ma/7]))
print('Shorted LED screen 15 columns (mA)',round(15*3.3/2.2,2))

# Ideal capacitor originally at open circuit voltage, Thevenin cell.
print('Step 8 mA, 1 ms. R (ohms), steady sag (mV), sag at 1 ms (mV) for 47/15 uF')
for r in (10,40,100):
    print(r,8*r,*(round(8*r*(1-exp(-1e-3/(r*c*1e-6))),1) for c in (47,15)))

print('20 x 30 s/day. Sleep uA, active mA, mAh/day, days at 378/540 mAh')
active_hours = 20*30/3600
for sleep in [3,15]:
    for active in [2,4,6]:
        daily = sleep/1000*(24-active_hours)+active*active_hours
        print(sleep,active,round(daily,3),round(378/daily),round(540/daily))
