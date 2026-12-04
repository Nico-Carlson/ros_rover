# ROS Rover — Student Handoff

New to the rover? Start here. This is the quick tour: how to set up the workspace, run the sim, find the useful commands, and see what still needs doing. The deeper notes are in `NOTES.md` and `DEVLOG.md`.

> **Quick status (2026-12-03):** The simulation works, and both Pi-to-ESP serial links have been checked on the real rover. The Pi receives lift, IMU, and battery data. The rover has **not** driven autonomously. The RPLIDAR S2 reports health status 2 and its head will not spin; the Pi also logged undervoltage with it plugged in. GPS is parked because no data has arrived. Don't treat the sim launch as a real-rover launch.

## Start here

If you only have a minute, read `NOTES.md` first. For more detail:

1. `README.md` — overview, architecture, simulation setup, and navigation behavior.
2. `NOTES.md` — current state, known problems, measurements, and quick reference. Check this first when in doubt about whether a value is a placeholder.
3. `DEVLOG.md` — detailed decisions and history. It is intentionally long; search it for the topic you are working on.
4. This guide — setup, useful commands, and the next hardware checks.

The workspace used in the examples is `~/rover_ws`.

## What the project is

It's an Ackermann-steered rover for forest navigation and data collection. The sim has point-to-point navigation, roaming inside a drawn boundary, localization, SLAM, scan gating, and a Qt control panel. Stuck detection is still on the someday list.

High-level simulated data flow:

```text
Gazebo -> ros_gz_bridge -> /scan, /imu, /gps/fix, /joint_states, /us/*
/scan -> scan_gate -> /scan_filtered -> rf2o -> odom covariance gate -> /odom_rf2o_cov
EKFs -> /odometry/local and /odometry/global
Nav2 -> velocity smoother -> collision monitor -> /cmd_vel -> Gazebo
RViz + boundary_canvas + roam + control_panel -> operator boundary patrol
```

`base_footprint` is the ground-level navigation frame; `base_link` is above it. The simulated LIDAR is on a lift and only sees a horizontal slice. Navigation is designed to run with the lift fully lowered. Ackermann steering cannot rotate in place.

## What to use to run the sim

### Best bet: Ubuntu 24.04 + ROS 2 Jazzy

The project dependencies and simulation have been exercised on Ubuntu 24.04 with ROS 2 Jazzy and Gazebo Harmonic. A native Ubuntu 24.04 workstation is the most predictable setup.

- **Linux:** use Ubuntu 24.04 directly, or a Linux container/distrobox configured with GUI access if you already know how to maintain one.
- **Windows/macOS:** the project does not have a verified native Windows/macOS setup. The most reliable route is an Ubuntu 24.04 VM with adequate graphics support, or SSH into a separate Ubuntu 24.04 development computer. WSL2/desktop forwarding and native ROS alternatives have not been tested with this Gazebo/RViz project; use them only if you can troubleshoot graphics and DDS yourself.
- **Raspberry Pi:** the real serial links work, but autonomous driving is not ready. The current blockers and next checks are listed below and in `NOTES.md`.

Install ROS 2 Jazzy for Ubuntu 24.04 by following the official [Jazzy installation guide](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html), including the desktop variant for RViz. Install Gazebo Harmonic and the ROS/Gazebo integration using the official [Gazebo installation guide](https://gazebosim.org/docs/harmonic/ros_installation/). Use the official instructions rather than mixing ROS distributions or Gazebo releases.

### Set up the workspace (development computer)

Commands below assume a bash-compatible terminal and Ubuntu 24.04. If using zsh, replace `setup.bash` with `setup.zsh`. Install rosdep and colcon if they are not already present:

```bash
sudo apt update
sudo apt install -y python3-rosdep python3-colcon-common-extensions
```

Copy the project folder from the school drive into `~/rover_ws`. Check that it contains `src/`, `protocol/`, and `firmware/`. The separately supplied `rf2o_laser_odometry` package needs to be at `~/rover_ws/src/rf2o_laser_odometry`.

```bash
source /opt/ros/jazzy/setup.bash
cd ~/rover_ws
rosdep update
rosdep install --from-paths src --ignore-src -r -y
colcon build
source install/setup.bash
```

If `rosdep init` has never been run on this computer, initialize it once with `sudo rosdep init`, then run `rosdep update`. Do not rerun initialization if it is already configured.

For **each new terminal** that will use ROS:

```bash
source /opt/ros/jazzy/setup.bash
source ~/rover_ws/install/setup.bash
```

After editing a package, rebuild that package from the workspace root before launching. Launch files use the installed copy, not the source tree:

```bash
cd ~/rover_ws
colcon build --packages-select rover_bringup
source install/setup.bash
```

Use `rover_description` instead when changing the model, world, or RViz config. If both packages changed, list both after `--packages-select`. Build all packages with `colcon build` when changing shared dependencies or when unsure which packages are affected.

## Connecting to a Pi over a phone hotspot

This is a way to get a shell on a machine; it does **not** make the unfinished hardware stack work. The development computer and Pi need to be on the same hotspot/network. Some phone hotspots isolate connected clients; if SSH cannot reach the Pi, check the hotspot's client-isolation setting and the Pi's Wi-Fi connection.

On the Pi, find its address and confirm SSH is installed/enabled:

```bash
hostname -I
```

Current hotspot details: user `rover-pi`, address `172.20.10.4` (this address can change). From the development computer:

```bash
ssh rover-pi@172.20.10.4
```

Type the password only when SSH asks for it. It is not stored in these notes or in a command. To copy a file from the development computer to the Pi:

```bash
scp <local-file> rover-pi@172.20.10.4:~/<destination-name>
```

For a remote shell, ROS commands run on the Pi and need ROS plus the workspace sourced **on the Pi**. If RViz/Gazebo are run on a different computer while ROS nodes run remotely, both machines need compatible ROS environments, the same `ROS_DOMAIN_ID`, DDS network discovery, and firewall/network settings. SSH alone does not provide ROS topic discovery. This remote-GUI arrangement is not a tested project workflow.

## Run the verified simulation

Open a terminal, source ROS and the workspace, then run the full simulation:

```bash
source /opt/ros/jazzy/setup.bash
source ~/rover_ws/install/setup.bash
ros2 launch rover_bringup sim_nav.launch.py
```

The full launch starts Gazebo, simulated sensors, scan gating, rf2o odometry, both EKFs, Nav2, RViz, the boundary canvas, roaming, and the control panel with staged delays. Give the stack time: Nav2 can take about 30 seconds after launch before it is active. The exact delays are placeholders, not guarantees. Gazebo runs server-only in this launch; open its GUI from another sourced terminal if desired:

```bash
gz sim -g
```

In RViz, use **2D Goal Pose** for point-to-point navigation. For patrol: press **New Boundary** in the control panel; set RViz Fixed Frame to `map`; use **Publish Point** to click at least three corners and close within 3 m of the first point; wait for `roam` to report that it loaded the boundary; then press **Start Patrol**. **Stop Patrol** cancels the goal. `boundary.yaml` is generated local runtime data.

Manual keyboard driving is for simulation only and only when Nav2 has no active goal:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

In the keyboard teleop, `k` stops; avoid `j`/`l` as noted in the project notes. Stop launch processes with Ctrl+C in the terminal that started them. Closing a Gazebo GUI window does not stop the simulation server.

### Run components separately

Use separate terminals, source ROS and the workspace in each, and start in this order; start Nav2 last so transforms/odometry are available:

```bash
ros2 launch rover_description sim.launch.py
ros2 launch rover_bringup lidar_odom.launch.py
ros2 launch rover_bringup ekf.launch.py
ros2 launch rover_bringup nav2.launch.py
```

The following launches also exist:

```bash
ros2 launch rover_description display.launch.py
ros2 launch rover_bringup slam.launch.py
ros2 launch rover_basics hello.launch.py
```

`slam.launch.py` is a separate mapping workflow. Do **not** run it together with the dual-EKF workflow: both publish `map -> odom`. The `ekf`, `lidar_odom`, and `nav2` launches accept `use_sim_time:=false` for future hardware-oriented work, but this flag alone does not make them hardware-ready. `sim_nav` uses simulated time and simulated sensor stand-ins.

## Command reference

Run ROS CLI commands in a terminal that has sourced both `/opt/ros/jazzy/setup.bash` and `~/rover_ws/install/setup.bash`.

### Workspace and build

```bash
cd ~/rover_ws
pwd
ls src
colcon build --packages-select rover_bringup
source install/setup.bash
colcon test --packages-select rover_bringup
colcon test-result --all --verbose
```

Use `rover_description` in place of `rover_bringup` for model/world/RViz edits. Run the tests that exist for the package you changed; coverage is limited.

### ROS graph, topics, and messages

```bash
ros2 node list
ros2 node info /controller_server
ros2 topic list -t
ros2 topic info /scan_filtered --verbose
ros2 topic echo /scan_filtered --once --truncate-length 0
ros2 topic hz /scan_filtered
ros2 topic bw /scan_filtered
ros2 service list -t
ros2 action list -t
```

Useful topic checks for the current simulation:

| Purpose | Topic(s) |
|---|---|
| Raw and lift-gated laser scans | `/scan`, `/scan_filtered` |
| rf2o and filtered odometry | `/odom_rf2o`, `/odom_rf2o_cov`, `/odometry/local`, `/odometry/global` |
| Simulated sensors | `/imu`, `/gps/fix`, `/gps/fix_cov`, `/joint_states` |
| Navigation output | `/cmd_vel`, `/cmd_vel_nav`, `/cmd_vel_smoothed` |
| Simulated ultrasonics and Nav2 range conversion | `/us/*`, `/us_range/*` |
| Boundary/patrol state | `/boundary_closed`, `/patrol_status`, `/roam_markers` |

`ros2 topic echo` truncates long arrays by default; use `--truncate-length 0` when inspecting all scan ranges. Use `ros2 topic info <topic> --verbose` to identify publishers/subscribers when data is missing. `ros2 topic hz` is useful for checking rates, but the Gazebo simulation runs slower than real time and its rate is not hardware performance evidence.

### Frames, parameters, and Nav2 readiness

```bash
ros2 run tf2_ros tf2_echo odom base_footprint
ros2 run tf2_ros tf2_echo map odom
ros2 param list /controller_server
ros2 param get /controller_server FollowPath.vx_max
ros2 lifecycle nodes
ros2 lifecycle get /bt_navigator
```

A successful `sim_nav` launch does not mean Nav2 is already active. Check the launch output and lifecycle state before sending a goal. If transforms are missing, check that Gazebo, `lidar_odom`, and EKF are running and that the scan is getting through the lift gate.

### Gazebo and logs

```bash
gz topic -l
gz sim -g
ros2 launch rover_bringup sim_nav.launch.py 2>&1 | tee ~/sim_nav.log
grep -iE 'abort|fail|error|occupied|progress' ~/sim_nav.log | tail -30
```

The launch log is often the fastest place to find a failed node or lifecycle transition. `ros2 doctor --report` can help when the ROS environment itself is misconfigured.

### Patrol services

```bash
ros2 service list -t
ros2 service call /start_patrol std_srvs/srv/Trigger {}
ros2 service call /stop_patrol std_srvs/srv/Trigger {}
ros2 service call /clear_boundary std_srvs/srv/Empty {}
ros2 topic echo /patrol_status
```

The roaming node needs a loaded boundary and should start inside or near it. It may warn about a missing boundary file until one is drawn in RViz. The control panel's sliders change live node parameters, but those changes are lost on relaunch; copy wanted values to `src/rover_bringup/config/nav2_params.yaml` and rebuild.

### Stop and recover cleanly

First stop each launch with Ctrl+C in its own terminal. If a node appears to remain, inspect processes before stopping a specific process:

```bash
ros2 node list
pgrep -af 'gz sim|parameter_bridge|robot_state_publisher|ekf_node'
```

Only after identifying the specific stale process, stop its PID with `kill <PID>`. Avoid broad `pkill -f` commands: they can match unrelated processes. Restart from a clean simulation for tests that compare positions; both EKFs initialize at `(0, 0)`.

## The bits that still need work

- The simulation is the only place autonomous navigation has been tested. Nothing has driven autonomously on the real rover.
- The Pi bridge and both ESP32 sketches are in place. Master and sensor serial links were checked on the rover; `/lift_down`, `/imu`, and `/battery_voltage` were seen on the Pi.
- The RPLIDAR S2 reports health status 2 and its head does not spin. The Pi logged undervoltage while it was plugged in. Neither cause is known yet.
- GPS is parked: no data arrived on the pins tried so far. The IMU is publishing, but its acceleration magnitude at rest is about 11.3 instead of 9.8; battery voltage needs a multimeter check.
- The real rover has no wheel encoders. rf2o and the navigation stack have only been exercised in simulation; Pi performance and field behavior are unknown.
- Ultrasonic integration on the real rover is not done. The costmap range layer currently uses simulated data.
- Don't send drive commands during hardware checks unless the rover is safely on blocks and motor power is handled deliberately. The auto-mode lift interlock and auto throttle/reverse/brake tests are still open.
- `/scan_filtered` silence needs a safe response. SLAM and the dual-EKF workflow both publish `map -> odom`, so don't run them together.
- Keep `nav2_params.yaml` and the custom Nav2 launch together; don't remove parameter blocks based on a guess.

## What to do next

If you're picking this up, start with the LIDAR and power problem:

1. Measure 5 V at the LIDAR power cable under load, try another micro-USB power cable, and repeat the power-only check. If health status stays at 2, suspect a faulty unit.
2. Track down the Pi undervoltage warning, with and without the LIDAR connected.
3. Once the scanner works, add its driver to `hardware.launch.py` and confirm `/scan` uses `lidar_link`.
4. With the rover safely on blocks and motor power off, check steering direction/swing, then test the auto-mode lift interlock and auto throttle/reverse/brake.
5. Compare `/battery_voltage` with a multimeter and check the IMU scale. GPS can wait; it hasn't produced data yet.
6. Only after those checks, work toward slow field tests. Keep uncertain measurements marked as guesses in `NOTES.md` and record results, including the failed attempts, in `DEVLOG.md`.

## When you change something

- Change one package at a time, then rebuild it and run the checks that exist for it.
- After a build, re-source the workspace before launching. ROS usually runs the installed copy, not the source file you just edited.
- Keep `NOTES.md` quick and current. Put the longer reasoning and test history in `DEVLOG.md`.
- Mark guesses as guesses. Don't turn an unmeasured hardware value into a fact.
- New executable scripts belong in `src/rover_bringup/scripts/`, must be executable, and must be added to `src/rover_bringup/CMakeLists.txt` for installation.
- After changing the xacro, build `rover_description` before testing it; package lookup resolves installed files. Define xacro properties/macros before use and verify XML remains inside its `<robot>` or `<world>` root.

## Where to look in the code

| Path | Responsibility |
|---|---|
| `src/rover_description/urdf/rover.urdf.xacro` | Model geometry, frames, sensors, measured/placeholder properties |
| `src/rover_description/urdf/rover.gazebo.xacro` | Gazebo plugins and simulated sensors |
| `src/rover_description/worlds/rover_world.sdf` | Simulation world and obstacles |
| `src/rover_description/launch/sim.launch.py` | Gazebo, model spawn, ROS-Gazebo topic bridge |
| `src/rover_bringup/launch/sim_nav.launch.py` | Full staged simulation bringup |
| `src/rover_bringup/launch/lidar_odom.launch.py` | Scan gate, simulated lift signal, rf2o, covariance gate |
| `src/rover_bringup/launch/ekf.launch.py` | Local/global EKFs, navsat transform, simulated GPS covariance |
| `src/rover_bringup/launch/nav2.launch.py` | Custom Nav2 node and lifecycle bringup |
| `src/rover_bringup/launch/slam.launch.py` | Separate SLAM mapping session |
| `src/rover_bringup/config/` | EKF, Nav2, and SLAM parameters |
| `src/rover_bringup/scripts/` | Scan gate, covariance helpers, boundary canvas, roaming, UI, ultrasonic converter |
| `src/rover_description/rviz/rover.rviz` | RViz layout used by the full simulation |

For the latest measurements, unresolved questions, and detailed decisions, search `NOTES.md` and `DEVLOG.md` before changing behavior.