# Rover Notes (quick reference)

Current state of the project for people working on it. For the full history, decisions and step-by-step instructions (and what to
paste into a new chat), see `DEVLOG.md`. For the public overview, see `README.md`. Last updated 2026-12-03.

## What this is

Autonomous Ackermann rover for forest navigation (data collection for another school's camera project).
Modes: (1) navigate to a GPS pin avoiding obstacles, (2) roam inside a boundary, (3) get unstuck (skipped for now). Mapping is secondary.

The navigation stack is tested in the Gazebo sim only. The ESP32 firmware and the Pi serial bridge now run on the real rover: both ESP32 links to the
Pi (master on `/dev/ttyAMA0`, sensor on `/dev/ttyAMA2`) are verified, the firmware was bench-tested, and the lift interlock is fixed (manual mode).
Nothing has driven autonomously. Two hardware problems are open as of 2026-12-03: the RPLIDAR S2 reports an internal error and its head never spins
(so there is no `/scan`), and the Pi logged undervoltage warnings. The GPS module is parked (no data). See `DEVLOG.md` section 15 for the session results.

## Stack

- ROS 2 Jazzy + Gazebo Harmonic, Ubuntu 24.04 in a distrobox on Arch (Hyprland)
- Hardware: Pi 5, 2x ESP32 (Arduino IDE, C++), RPLIDAR S2, GPS, IMU, ultrasonics (removed from the real rover for now; simulated)
- Pi code in Python, firmware in C++
- Parts (from listing titles, specs from memory, NOT verified): HC-SR04 ultrasonics (5 V echo needs level shifting for the ESP32), NEO-6M GPS
  (~2.5 m accuracy), MPU-6050 IMU (NO magnetometer, so no heading), DIHOOL scissor lift (~0.83 m travel listed; the xacro says 1.2192 m, reconcile)
- The real rover has NO wheel encoders. Wheel odometry exists only in the sim and is not fused.

## Status

Done in the sim:

- Robot model, Gazebo sim, obstacle world, simulated ultrasonics, SLAM (separate mode)
- Dual EKF: odom filter (IMU + rf2o) and map filter (adds noisy GPS via navsat_transform)
- rf2o LIDAR odometry, scan gating (lift down only), Nav2 (Smac Hybrid + MPPI, rolling costmaps)
- Boundary drawing, roaming, goal watchdog, control panel with parameter sliders
- Ultrasonic range layer in both Nav2 costmaps (sim converter `us_to_range`); LIDAR is blind below ~0.57 m
- rf2o speed gate and 22 extra sim trees (localization no longer blows up); `/patrol_status` topic; canvas slab shows only while drawing
- `exec_depend` entries in `rover_bringup` and `rover_description` (rosdep check clean). On the Pi: `rosdep install --from-paths src --ignore-src -r -y --skip-keys "cmake_modules ros_gz_sim ros_gz_bridge joint_state_publisher_gui"`

Firmware and the Pi link:

- Plain UART serial between the Pi and the two ESP32s (text lines with a checksum; `protocol/SPEC.md` is the source of truth) replaced micro-ROS, which lagged
  badly in the old build (cause never found). Both sketches (`firmware/master_serial`, `firmware/sensor_serial`) are written and the pure logic is tested on the PC.
- Real rover, bench (2026-11-12): RC pulses measured, receiver failsafe set (loss of the transmitter brakes), sensor-to-master safety link works, tilt sensor calibrated,
  and the motor, brake, steering, lift and reverse-relay outputs tested with the wheels off the ground.
- Real Pi, master link (2026-11-19): `MODE` in, `CMD` out, `/rover/*` topics at a steady 10 Hz, auto steering moves the servo. The lift interlock was fixed and verified in manual mode.
- Real Pi, sensor link (2026-12-03): sensor ESP `Serial` (UART0, GPIO 1/3) wired to Pi UART2 (`/dev/ttyAMA2`). `esp_bridge` opens both real ports. Verified: `/lift_down`
  follows the lift; `/imu` 50.003 Hz (std dev 0.00004 s), gyro near 0 at rest, left turn gives positive z. `/battery_voltage` reads 40.3 V but was NOT checked against a multimeter.
  Accel magnitude at rest is about 11.3 where 9.8 is expected (about 15% high; scale or range, unchecked).
- `hardware.launch.py` was run once on the Pi with the real ports (2026-12-03, no goal sent, output not captured; reported no errors). The laptop saw all Pi topics, so the
  network and `ROS_DOMAIN_ID` match. There was no `/scan` because no LIDAR driver is in the launch.
- NOT done: auto throttle/reverse/brake from `CMD`, the auto-mode lift interlock test, the swing angle and real max steer angle, brake on the lever, speed-vs-DAC calibration, GPS.

Open hardware problems (2026-12-03):

- RPLIDAR S2: the driver (`sllidar_ros2`, copied from `~/rover_ws_old/src`, builds) reads the serial number, firmware 1.02 and hardware rev 18, but the unit reports health status 2
  (internal error) on every start and the head never spins. A software reset (`A5 40`) works but does not clear it. Cause unknown (guesses: motor not getting power, or a faulty unit).
- Pi undervoltage: `dmesg` showed `Undervoltage detected!` repeating while the LIDAR was plugged in. Cause unknown. Possible link to the LIDAR power path, not confirmed.
- GPS: no bytes arrive on any tried pin; the module is parked as a known problem.

Open:

- Stuck detector + recovery: skipped for now (decided); the roaming branch was merged without it.
- Sliders reading real values at startup (they start at values hard-coded in `control_panel.py`).
- Behavior when `/scan_filtered` goes silent (Nav2 would look like "no obstacles").
- Real heading source for GPS fusion on hardware (the sim IMU is a perfect compass). A design and `heading-estimate` branch code exist (see DEVLOG section 10 and 14); none of it has run on hardware.
- Realistic sim IMU noise; tune covariances against real data.
- Hardware: the problems above, the auto-mode tests, the RPLIDAR driver in `hardware.launch.py`, field testing.

## Run it (sim)

```
cd ~/rover_ws
colcon build --packages-select rover_bringup     # after ANY edit; launch uses the installed copy
ros2 launch rover_bringup sim_nav.launch.py
```

One command starts: sim (0 s), us_to_range + rf2o + scan gate (10 s), EKFs (15 s), Nav2 (22 s), RViz (25 s), canvas (26 s), roam (30 s), panel (30 s). All delays are guesses. Nav2 needs ~30 s
more to become active ("Managed nodes are active"). Gazebo runs server-only (no window): attach one with `gz sim -g` in another terminal.

- Point to point: RViz "2D Goal Pose".
- Manual driving only when Nav2 has no goal: `ros2 run teleop_twist_keyboard teleop_twist_keyboard` (avoid `j`/`l`; `k` stops).
- Stop: Ctrl+C in the launch terminal. Closing the Gazebo window does NOT stop the sim. If stuck:
  `pkill -9 -f "gz sim"; pkill -9 -f parameter_bridge; pkill -9 -f robot_state_publisher; pkill -9 -f ekf_node`
- Start fresh before any test comparing positions (EKFs start at (0, 0)).
- Log to a file when the output scrolls too fast: `ros2 launch rover_bringup sim_nav.launch.py 2>&1 | tee ~/sim_nav.log`, then
  `grep -i "abort\|fail\|occupied\|progress" ~/sim_nav.log | tail -20`
- `slam.launch.py` is NOT part of `sim_nav` and conflicts with the EKF (both publish `map -> odom`).

## Test the Pi bridge on the PC (no ESP needed)

Use fixed pty names (plain socat numbers change on every restart):

```
socat -d -d pty,raw,echo=0,link=/tmp/bridge_master pty,raw,echo=0,link=/tmp/esp_master     # terminal A
socat -d -d pty,raw,echo=0,link=/tmp/bridge_sensor pty,raw,echo=0,link=/tmp/esp_sensor     # terminal B
ros2 run rover_bringup esp_bridge.py --ros-args -p master_port:=/tmp/bridge_master -p sensor_port:=/tmp/bridge_sensor   # terminal C
```

Write test lines to `/tmp/esp_sensor` (`LIFT`, `BAT`, `IMU`, `GPS`) or `/tmp/esp_master` (`MODE`) and `ros2 topic echo` the result; `cat /tmp/esp_master` shows the `CMD` lines. Example lines with
valid checksums: `LIFT,1,0*16`, `MODE,1,0,0,0*02`, `IMU,0.10,0.00,9.81,0.000,0.000,0.200*62`, `GPS,1,9,48.1234567,-114.1234567,900.5,1.20*66`. See DEVLOG 7.4 for the expected results.

## Control panel and patrol

- Panel (PyQt5) opens with `sim_nav`. Buttons: New Boundary, Start Patrol, Stop Patrol. Mode toggle (Point to point / Boundary) only greys out those buttons; it does not stop a running patrol.
- Draw a boundary: press New Boundary (stops patrol, clears the old shape), set RViz Fixed Frame to `map`, use "Publish Point" for 3+ corners, click within 3 m of the first point to close. It saves
  `config/boundary.yaml` (git-ignored) and announces `/boundary_closed`; roam reloads it. Wait for roam to print `Loaded boundary with N corners`, then press Start Patrol.
- The green canvas slab is hidden until you press New Boundary and disappears when the polygon closes, so press New Boundary first even on a fresh start (Publish Point needs the slab to land on).
- Roam starts without a boundary file (warns); Start Patrol answers "No boundary yet" until one exists.
- Services: `/start_patrol`, `/stop_patrol` (Trigger, on `roam`), `/clear_boundary` (Empty, on `boundary_canvas`). Topics: `/boundary_closed`, `/patrol_status` (String, 1 Hz: state, goals
  ok/failed/canceled, unvisited cells; canceled covers Stop Patrol and the watchdog). Markers: `/roam_markers` (boundary line, goal ball).
- The rover should be inside or near the polygon at start, or roam prints `No goal found inside the boundary`.
- Goal watchdog: `roam` parameter `goal_timeout` (90 s sim time, placeholder) cancels a goal that runs too long. A goal that is never accepted is not covered.
- Sliders set a DOUBLE parameter via the node's `set_parameters` service when released. Roam: `goal_timeout`. controller_server: `FollowPath.vx_max`, `FollowPath.wz_max`,
  `general_goal_checker.yaw_goal_tolerance`, `general_goal_checker.xy_goal_tolerance`. Local and global costmap: `inflation_layer.inflation_radius`, `inflation_layer.cost_scaling_factor`.
- Slider limits start at values hard-coded in `control_panel.py`, not read from the nodes. Changes last only until relaunch: copy keepers into `nav2_params.yaml`. A "(rejected)" label means the
  node refused the value (often an integer-typed parameter or one that cannot change at runtime).
- `FollowPath.CostCritic.cost_weight` (3.81) exists but has no slider.
- Local vs global (my reading of Nav2, not tested here): global = planner routes and "Start occupied" failures; local = how the controller passes obstacles and "Failed to make progress".
  Keep local at or below global.
- The panel shows `/patrol_status` in a label under the sliders. If no message arrives for 5 s (placeholder) it shows "no status (roam not running?)".

## Known roaming problems

- Latest run: 34 succeeded, 5 aborted, 4 "Failed to make progress". Remaining aborts: cancels (watchdog), "Start occupied" next to trees, occasional planner timeouts.
- Gazebo server-only (`-s`) gained only ~2% in `/scan` rate; kept for convenience.
- "Failed to make progress" mid-route: the behavior tree clears the local costmap and retries, usually recovering. Cause unknown (a stale costmap obstacle is a guess).
- `yaw_goal_tolerance` is 3.14 (committed). The heading hypothesis behind it is UNSUPPORTED by testing.

## Environment quirks

- Login shell is fish, but ROS work happens in zsh (ROS has no fish setup script). Type `zsh` first.
- zsh config is `~/.config/zsh/.zshrc` (ZDOTDIR), NOT `~/.zshrc`. `QT_QPA_PLATFORM=xcb` is set there so Gazebo/RViz run through XWayland.
- Hyprland custom settings go in `~/hakuspace-control/hyprland-custom.lua`, never `config.lua` (`xwayland.force_zero_scaling = true` keeps RViz sharp at 0.67 scale).
- Do NOT set `QT_SCALE_FACTOR` (black flashing in RViz).
- `ModuleNotFoundError: rclpy` means ROS is not sourced in that terminal: use zsh.
- RViz started by hand needs `--ros-args -p use_sim_time:=true` (`sim_nav` handles this).
- With Fixed Frame `map`, odom-attached things shake (map -> odom follows noisy sim GPS). Use `odom` to watch driving, `map` only to click boundary points.

## Workflow gotchas

- Edit a package, then `colcon build --packages-select <pkg>` from `~/rover_ws`, then launch.
- New package: open a new terminal (or `source ~/.config/zsh/.zshrc`).
- Every new script goes in `install(PROGRAMS ...)` in `rover_bringup/CMakeLists.txt` and needs `chmod +x`.
- After editing a xacro, build BEFORE testing it with `xacro` or `gz sdf` (`$(find ...)` reads the installed copy).
- Xacro macros must be defined above the lines that call them.
- A block pasted outside `</robot>` or `</world>` is silently ignored; every world `<plugin>` must be a sibling. Check with `grep -n` / `sed -n`.
- A YAML paste can replace the file instead of appending. Check the keys after editing `ekf.yaml`.
- A sensor numbered `odom1` with no `odom0` is ignored by robot_localization. Number from 0.
- A stale launch causes odd symptoms (old GUI, wheels stacked at the origin). Check `ros2 node list`.
- Do not delete blocks from `nav2_params.yaml` assuming they are unused: our own `nav2.launch.py` replaces the stock one because the stock one starts the docking server and aborts when it fails.
- Check `git log` / `git diff` before assuming a change is not committed.
- Known harmless warnings: EKF `Failed to meet update rate!` (watch on the Pi), `/rf2o_laser_odometry` listed twice, `controller_server.verbose not found`, one-time `Invalid frame ID "odom"`
  if Nav2 starts before the EKF, `/cmd_vel_teleop` in the topic list, rf2o `Waiting for laser_scans....`.
- Sim runs slow (Gazebo real-time factor ~52 to 55%, `/scan` ~6.7 Hz). Not representative of the Pi.
- rf2o publishes impossible speeds sometimes (seen: 18 m/s). `odom_covariance.py` drops them (`max_speed` 1.5, `max_yaw_rate` 2.0); keep this gate on hardware too. Without it the EKFs blow up
  (positions of hundreds of meters).
- RViz config: `sim_nav` loads the INSTALLED `rover.rviz`. Save with File > Save Config As into `~/rover_ws/src/rover_description/rviz/rover.rviz`, then rebuild `rover_description`; a plain Save Config is
  overwritten by the next build (check with `diff` of the `src` and `install` copies).
- If `us_to_range` is not running, short obstacles silently vanish from the costmaps.
- `ros2 topic echo` truncates arrays to 128 entries: use `--truncate-length 0` (count rays with `grep -o inf | wc -l`).

## Pi (hardware) quick reference

- Pi 5, hostname `roverpi-desktop`, user `rover-pi`, Ubuntu 24.04 + ROS 2 Jazzy, workspace `~/rover_ws` (old one: `~/rover_ws_old`). Run ROS commands in zsh (`zsh`). The laptop's user is different, and a
  `/dev/ttyAMA0: No such file` error means the command ran on the laptop, not the Pi.
- Ports: `/dev/ttyAMA0` master ESP (header UART0), `/dev/ttyAMA2` sensor ESP (uart2 overlay), `/dev/ttyUSB0` RPLIDAR adapter. Only one program can read a port at a time (close picocom before the bridge).
- Pi-side checks: `picocom -b 115200 /dev/ttyAMA2` shows the sensor lines; `sudo dmesg | tail` needs sudo; `pinctrl` is not installed.
- Run the bridge alone: `ros2 run rover_bringup esp_bridge.py --ros-args -p master_port:=/dev/ttyAMA0 -p sensor_port:=/dev/ttyAMA2`. Or the full launch:
  `ros2 launch rover_bringup hardware.launch.py master_port:=/dev/ttyAMA0 sensor_port:=/dev/ttyAMA2` (starts the bridge, then rf2o, EKF, Nav2, canvas and roam on timers; `roam` sends no goals until `/start_patrol` is called).
- RViz and the panel run on the laptop: `ros2 launch rover_bringup control.launch.py`.
- LIDAR: `ros2 launch sllidar_ros2 sllidar_s2_launch.py frame_id:=lidar_link` (vendor defaults: `/dev/ttyUSB0`, 1000000 baud, `DenseBoost`; the default `frame_id` is `laser`, which the model does not use).
  The adapter has two micro-USB ports: power from the rover's 5 V converter, data to the Pi's USB port.
- Never have an ESP's USB cable and its Pi UART wires connected at the same time.

## Firmware and bench notes

- Layout: `protocol/` is NOT a ROS package (`protocol.py`, `bridge.py`, `kinematics.py`, `cpp/`, tests). `firmware/master_serial/` and `firmware/sensor_serial/` hold COPIES of the `protocol/cpp/` files
  they need; re-copy after any change.
- Tests: `cd ~/rover_ws/protocol && python3 -m pytest -q` (run from inside `protocol/`). C++: `cd ~/rover_ws/protocol/cpp && g++ -Wall -o test_protocol test_protocol.cpp protocol.cpp watchdog.cpp drive.cpp reverse_guard.cpp mode_switch.cpp brake.cpp tilt.cpp safety_link.cpp && ./test_protocol | grep FAIL`
  (no output = pass).
- Each sketch has a `FILL IN` block at the top for pins, pulse ranges and thresholds. `ENABLE_OUTPUTS` 0 in the master means no motor pin is touched.
- USB and the Pi link share UART0: unplug the Pi to flash, and set `DEBUG_PRINT` to 0 before wiring the Pi.
- RC pulses measured 2026-11-12 (us): steer ch1 983 / 1511 / 2051 (left / rest / right); throttle+brake ch2 1001 (full throttle) / 1554 rest / 2061 (brake); lift ch6 983 down / 1515 / 2048 up; mode ch5 982 / 1514 / 2048
  (up = autonomous); reverse ch7 about 979 off / 2045 held. Proposed constants from these: `THROTTLE_PULSE_MIN` 1010, `THROTTLE_PULSE_MAX` 1500, `BRAKE_PULSE_MIN` 1900, `REVERSE_PULSE_MIN` 1700 (confirm they are in the sketch).
- Failsafe: with the transmitter off the receiver keeps sending centred pulses, so the master never sees "no signal". The transmitter's failsafe is therefore part of the safety design: ch2 set to the brake end
  (verified, under 1 s), ch7 set to about 980. Mode ch5 drops to the dead zone, which is manual, so a lost transmitter can never leave the rover in autonomous.
- Safety link (sensor to master, pins 16/17, one way, shared ground): 4-byte packet at 10 Hz (magic, sequence, flags, CRC-8). Flags: danger, warning, lift not down. Danger and warning hold until the next good packet.
  Danger stops and brakes AUTONOMOUS driving only; manual ignores it. Stale (350 ms, PLACEHOLDER) only shows in the debug line. "Lift not down" defaults to true (fail-safe) and forces throttle 0 and brake on in
  manual and auto. The earlier interlock bug is fixed (2026-11-19, manual mode); the auto-mode interlock is untested.
- Tilt sensor: the MPU6050 is mounted upside down about the X axis, so the Y and Z signs are flipped and level offsets are applied in the sensor sketch's `FILL IN` block.
- Bridge topics: `/lift_down`, `/battery_voltage`, `/rover/autonomous`, `/rover/danger`, `/rover/warning`, `/rover/brake`, `/rover/esp_link_ok`, `/imu`, `/gps/fix`. `/cmd_vel` -> `CMD` at 20 Hz through the master.
  The bridge exits at startup if either serial port is missing.
- 2026-11-19: lift interlock fixed and verified on the bench (manual mode). Sensor pins verified. Auto-mode interlock untested.
- 2026-11-19: sensor sketch sends IMU (50 Hz), LIFT (10 Hz), BAT (1 Hz) and GPS (per GGA). Verified on the Pi 2026-12-03: LIFT, BAT, IMU. GPS still gives no data.
- Auto steering: positive `CMD` turn rate steered left (recalled from the 2026-11-19 bench, not written down then), so `STEER_AUTO_SIGN` is unchanged. The swing angle and real max steer angle are NOT measured.
- Master firmware: the debug forwarding change in `master_serial.ino` (to `/rover/master_debug`) is in the repo but NOT flashed to the master yet.

## Frames and rules

- `base_footprint`: on the ground under the rear axle center. `base_link`: one wheel radius above it (X forward, Y left, Z up). `lidar_link` rides on `lift_platform` (prismatic `lift_joint`).
- Drive and navigate only with the lift fully down. The lift has limit switches only (no position feedback).
- Ackermann cannot turn in place: always send forward speed with turn rate.
- The sim plugin keeps the last `/cmd_vel` until a new one arrives. The real firmware has a timeout: the master ignores a `CMD` older than 500 ms (PLACEHOLDER) and `esp_bridge` sends speed 0 when `/cmd_vel` is older
  than 0.5 s. Untested on hardware.
- The LIDAR scans a flat plane (~0.57 m in the sim). Keep the GPS, IMU, and any mast out of that plane. Anything lower is a blind spot for the 2D LIDAR.
- Ultrasonics (sim): one front, one rear and four corner sensors at 45 deg outward, narrow cones, so the sides between corners are not covered. Real firmware should publish `sensor_msgs/Range` on the `/us_range/*` topics.
- Datum (45.0, -110.0) lives in THREE places that must match: world file, `ekf.yaml`, `boundary_canvas.py` parameters. All placeholders until the real test site is chosen.
- Hardware: leave `sim_lift_signal.py`, `gps_covariance.py` (and the `gps/fix_cov` remap) and `us_to_range.py` out of the Pi launch (`sim:=false` on `lidar_odom.launch.py` and `ekf.launch.py` does this). `esp_bridge` takes
  their place and is started by `hardware.launch.py`. The Pi must treat a missing `/lift_down` as "lift not down". On real hardware the EKF must fuse IMU yaw RATE only (the MPU6050 has no heading).

## Data flow (sim)

Gazebo -> ros_gz_bridge -> `/scan`, `/imu`, `/gps/fix`, `/odom` (unused by the EKFs), `/joint_states`, `/us/*`.
`/scan` -> `scan_gate` -> `/scan_filtered` -> rf2o -> `/odom_rf2o` -> `odom_covariance` -> `/odom_rf2o_cov`.
EKFs: `ekf_filter_node` (odom frame, `/odometry/local`, owns `odom -> base_footprint`) and `ekf_filter_node_map` (`/odometry/global`, owns `map -> odom`). Nav2 reads `/odometry/local` and `/scan_filtered`.
Velocity chain: `cmd_vel_nav` -> velocity smoother -> `cmd_vel_smoothed` -> collision monitor -> `/cmd_vel`.
Ultrasonics: `/us/*` (5-ray scans) -> `us_to_range` (sim only) -> `/us_range/*` (Range) -> `range_layer` in both costmaps (between `obstacle_layer` and `inflation_layer`).

## Placeholders (replace with real values)

| Item                                                     | Value                                                      | Status                                                           |
| -------------------------------------------------------- | ---------------------------------------------------------- | ---------------------------------------------------------------- |
| Wheelbase, wheel radius/width, chassis L x W x H         | 0.686, 0.15875/0.1016, 1.118 x 0.562 x 0.457               | measured                                                         |
| Track width                                              | 0.559                                                      | measured, nearly equal to chassis width, recheck                 |
| Ultrasonic mounting height                               | 0.0762 m above the wheel tops                              | measured                                                         |
| Total mass                                               | ~30 kg                                                     | placeholder (xacro `chassis_mass` 24.0)                          |
| Ground clearance                                         | 0.08                                                       | placeholder                                                      |
| Max steer angle                                          | 0.7 rad                                                    | placeholder                                                      |
| `minimum_turning_radius`                                 | 0.8                                                        | derived from the placeholder steer angle                         |
| MPPI speeds                                              | `vx_max` 0.65, `vx_min` -0.45, `wz_max` 1.0                | untested guesses                                                 |
| Goal tolerances                                          | `xy` 0.5, `yaw` 3.14                                       | tuned in the sim only                                            |
| Costmap `inflation_radius`                               | 1.5                                                        | placeholder (old project); `cost_scaling_factor` 1.0             |
| Lift platform mass/size/speed, `lift_travel`             | 5 kg / 0.4 x 0.4 m / 0.05 m/s / 1.2192 m                   | placeholder                                                      |
| Sensor positions, ultrasonic angles/cone/range           | see xacro (ultrasonics: `us_side_y` 0.28, `us_angle` pi/4) | placeholder                                                      |
| Sim GPS noise and covariance                             | 1.5 m / 2.25 m^2                                           | placeholder                                                      |
| rf2o speed / yaw-rate variance                           | 0.01 / 0.01                                                | placeholder guesses                                              |
| Scan gate `lift_timeout`, lift down threshold            | 1.0 s, 0.01 m                                              | placeholder                                                      |
| `sim_nav` start delays                                   | 10, 15, 22, 25, 26, 30, 30 s                               | guesses                                                          |
| `hardware.launch.py` start delays                        | 5, 10, 17, 21, 25 s                                        | guesses                                                          |
| Nav2 footprint                                           | [0.902, +-0.33] to [-0.216, +-0.33]                        | derived from the xacro, depends on track width                   |
| rf2o gate limits                                         | 1.5 m/s, 2.0 rad/s                                         | placeholder (generous guesses)                                   |
| Extra sim trees                                          | `tree_5` to `tree_26`                                      | placeholder positions                                            |
| Range layer (`phi`, thresholds, `clear_on_max_reading`)  | 1.2, 0.2 / 0.8, true                                       | from memory, not tuned                                           |
| Serial baud / safety link timeout                        | 115200 / 350 ms                                            | placeholder (timeout from the old firmware)                      |
| Command timeout (master and `esp_bridge`) / mode timeout | 500 ms / 500 ms                                            | placeholder                                                      |
| Reverse settle time                                      | 500 ms                                                     | placeholder                                                      |
| Brake retract time                                       | 2000 ms                                                    | placeholder                                                      |
| `esp_bridge` steering clamp                              | 30 deg                                                     | placeholder                                                      |
| Drive full scale / stop band                             | 1.5 m/s / 0.05 m/s                                         | placeholder                                                      |
| `gyro_variance` / `accel_variance` / `gps_uere`          | 0.0004 / 0.04 / 1.5                                        | placeholder (bridge parameters)                                  |
| IMU / GPS / BAT / LIFT rates                             | 50 Hz / per new fix / 1 Hz / 10 Hz                         | placeholder                                                      |
| RC pulse constants (throttle, brake, reverse)            | 1010 / 1500, 1900, 1700                                    | proposed from the 2026-11-12 measurements, confirm in the sketch |

## Open questions

- Exact ultrasonic model, RPLIDAR S2 variant (30 m or 18 m), real GPS antenna position (needs a mast, out of the LIDAR plane), real mass / clearance / steer angle / lift speed.
- Do the real wheels sit outside the chassis?
- Is the DIHOOL lift confirmed at ~0.83 m travel? Reconcile with the xacro before relying on LIDAR height.
- Heading source for GPS fusion on the real rover.
- Does rf2o hold up on rough, cluttered forest terrain? Pi CPU cost of rf2o + Nav2 (S2 gives 3200 points per scan) and Smac's ~29 s configure are unmeasured.
- Why rf2o spikes (scan timing?)
- Stuck detector needs a second signal besides rf2o speed (rf2o fails in empty scenes and spikes).
- Auto-mode lift interlock test, then the remaining output tests (brake on the lever, swing angle and max steer angle, lift speed, speed-vs-DAC calibration).
- GPS: where the wires land on the sensor ESP, which pins to use, and why no bytes arrive (parked). IMU: the mounting offset decision (about 13 deg roll, about 12 deg pitch if the rover was level) and the accel scale (reads about 15% high).
- Throttle controller and brake driver model numbers; which supply each part sits on (36 to 42 V pack versus parts rated 27 to 30 V); an emergency cut-off.
- Is the battery divider right? `/battery_voltage` reads 40.3 V; compare with a multimeter.
- Why does the RPLIDAR report health status 2 with the head still, and why does the Pi log undervoltage with it plugged in? Next checks: 5 V at the LIDAR power cable under load, a different micro-USB power cable, then suspect the unit.
- Launch on the Pi: `hardware.launch.py` ran once with the real ports (2026-12-03) but still lacks the RPLIDAR driver and a Nav2 params file without the range layer.

## Repo layout

- Repo: github.com/Nico-Carlson/ros_rover (private), local folder `~/rover_ws`
- `src/rover_basics`: ament_python practice package
- `src/rover_description`: ament_cmake. `urdf/rover.urdf.xacro` (model), `urdf/rover.gazebo.xacro` (Gazebo plugins and sensors), `worlds/rover_world.sdf`, `launch/display.launch.py`, `launch/sim.launch.py`,
  `rviz/rover.rviz` (saved config used by `sim_nav`)
- `src/rover_bringup`: ament_cmake
  - `config/`: `slam_mapping.yaml`, `ekf.yaml`, `nav2_params.yaml`, `boundary.yaml` (git-ignored)
  - `launch/`: `slam`, `ekf`, `lidar_odom`, `nav2`, `sim_nav`, `hardware` (Pi), `control` (laptop)
  - `scripts/`: `gps_covariance`, `odom_covariance`, `scan_gate`, `sim_lift_signal`, `boundary_canvas`, `roam`, `control_panel`, `us_to_range`, `esp_bridge`
- `src/rf2o_laser_odometry`: cloned separately, git-ignored, NOT in this repo. Fetch:
  `cd ~/rover_ws/src && git clone -b ros2 https://github.com/MAPIRlab/rf2o_laser_odometry.git`, then `colcon build --packages-select rf2o_laser_odometry`
- `src/sllidar_ros2`: the RPLIDAR driver, copied by hand from `~/rover_ws_old/src` into the Pi's `src/` (vendor code, not committed; consider git-ignoring it like rf2o). Builds; the LIDAR unit itself is faulty or underpowered.
- Branches: `serial-protocol` (firmware, bridge, Pi link; not merged or tagged yet) and `heading-estimate` (heading fit, `goal_node`; pushed, watchdog untested, do not run on the real rover).
- `protocol/` (not a ROS package): serial protocol (`protocol.py`, `bridge.py`, `kinematics.py`, `cpp/`) with its tests and `SPEC.md`
- `firmware/master_serial/`, `firmware/sensor_serial/`: the two ESP32 sketches (compile with the Arduino IDE)
- Measurements live as `xacro:property` values at the top of the xacro. Edit those, not the geometry.
