# NV-300 "Skarv" Warehouse Robot: Product Manual

## 1. Overview
The NV-300 Skarv is an autonomous warehouse robot designed to move shelving units weighing up to 340 kg. It was released in March 2023 and is the best-selling product from Nordvale Robotics. It navigates using a 360-degree LiDAR sensor and a floor-marker grid.

## 2. Technical Specifications
- Maximum payload: 340 kg
- Top speed: 1.8 m/s when empty, 1.1 m/s when loaded
- Battery: 48V lithium iron phosphate (LiFePO4), 2.4 kWh
- Battery runtime: 7.5 hours of continuous operation
- Full charge time: 95 minutes using the SkarvDock charger
- Operating temperature: -5 °C to 40 °C
- Weight: 112 kg
- Ingress protection rating: IP54

## 3. Charging
The robot returns automatically to the nearest SkarvDock when the battery drops below 15%. Fast charging to 80% takes 55 minutes. Do not charge the robot in temperatures below 0 °C, as this damages the cells. A solid blue light on the dock means charging is complete; a pulsing amber light means charging is in progress.

## 4. Error Codes
- E12: LiDAR sensor obstructed. Clean the sensor dome with a dry microfibre cloth.
- E27: Floor-marker grid not detected. Check that markers are not worn or covered.
- E41: Overload detected. Remove weight until the load is below 340 kg.
- E58: Battery temperature too high. Move the robot to a cooler area and wait 20 minutes.
- E90: Critical drive motor fault. Contact Nordvale support; do not attempt to repair.

## 5. Maintenance
Wheels should be inspected every 500 operating hours and replaced after 4,000 hours. The LiDAR dome should be cleaned weekly. A full service by a certified technician is required every 12 months to keep the warranty valid.

## 6. Warranty
The NV-300 comes with a 30-month warranty covering manufacturing defects. The battery is covered separately for 5 years or 2,000 charge cycles, whichever comes first. Damage caused by operation outside the specified temperature range is not covered.

## 7. Safety
The robot stops within 0.4 seconds when its safety bumper is triggered. Humans must keep at least 1 metre distance when the robot is moving a loaded shelf. The emergency stop button is a red mushroom button located at the rear of the chassis.
