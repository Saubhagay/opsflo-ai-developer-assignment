# Sensor Inspection and Calibration Guide

## Temperature sensors
The plant uses PT100 probes. If a probe shows no reading, check the connector and cable first, since most failures are broken wires near the probe head. At 0 C a healthy PT100 measures 100 ohms, and at 100 C it measures about 138.5 ohms.

Calibrate every 6 months against a reference thermometer at two points, an ice bath and boiling water. Replace the probe if the error is more than 1.5 C at either point.

## Pressure transmitters
Transmitters give a 4-20 mA signal. A signal below 3.8 mA means a broken wire or loss of supply. To zero the transmitter, isolate it from the process, vent it to atmosphere and press the zero button for 5 seconds. Calibrate every 12 months using a dead-weight tester.

## Proximity sensors
Set the gap between the sensor face and the target to 4 mm. Metal chips on the face cause false triggers, so wipe it at every shift change. If the indicator light works but the controller sees no signal, test the input channel with a spare sensor.

## Erratic readings
Readings that jump without a real process change are usually caused by electrical noise or a loose terminal. Tighten the terminals, check that the cable shield is earthed at the panel end only, and keep signal cables at least 200 mm away from motor cables.
