# ROS Rover — Student Handoff

This is the practical starting point for the next student team: setting up a development machine, running the verified simulator, finding the right commands, and choosing safe next steps. It complements (does not replace) the project history and current-state notes.

> **Important status boundary:** The ROS 2 stack and rover are tested in **Gazebo simulation only**. A Raspberry Pi hardware bringup, ROS-to-ESP32 bridge, and current ESP32 firmware are **not implemented as a working system**. Do not expect `sim_nav.launch.py` to control the physical rover. Treat every hardware value below as provisional until measured and reviewed.

## Start here

Read these in order:

1. `README.md` — overview, architecture, simulation setup, and navigation behavior.
2. `NOTES.md` — current state, known problems, measurements, and quick reference. Check this first when in doubt about whether a value is a placeholder.
3. `DEVLOG.md` — detailed decisions and history. It is intentionally long; search it for the topic you are working on.
4. This guide — workstation setup, command reference, workflow, and handoff priorities.

The repository is `Nico-Carlson/ros_rover`, default branch `main`. The local colcon workspace used in examples is `~/rover_ws`.

## What the project is

An Ackermann-steered outdoor rover concept for forest navigation and data collection. The intended features are point-to-point navigation, roaming inside an operator-drawn boundary, and eventually stuck detection/recovery. The repository currently implements the robot model, Gazebo simulation, localization, SLAM, scan gating, simulated Nav2 navigation, boundary roaming, and a Qt control panel.

High-level simulated data flow:

```text
Gazebo -> ros_gz_bridge -> /scan, /imu, /gps/fix, /joint_states, /us/*
/scan -> scan_gate -> /scan_filtered -> rf2o -> odom covariance gate -> /odom_rf2o_cov
EKFs -> /odometry/local and /odometry/global
Nav2 -> velocity smoother -> collision monitor -> /cmd_vel -> Gazebo
RViz + boundary_canvas + roam + control_panel -> operator boundary patrol
```

`base_footprint` is the ground-level navigation frame; `base_link` is above it. The simulated LIDAR is on a lift and only sees a horizontal slice. Navigation is designed to run with the lift fully lowered. Ackermann steering cannot rotate in place.

## Supported development environment

### Recommended: Ubuntu 24.04 + ROS 2 Jazzy

The project dependencies and simulation have been exercised on Ubuntu 24.04 with ROS 2 Jazzy and Gazebo Harmonic. A native Ubuntu 24.04 workstation is the most predictable setup.

- **Linux:** use Ubuntu 24.04 directly, or a Linux container/distrobox configured with GUI access if you already know how to maintain one.
- **Windows/macOS:** the project does not have a verified native Windows/macOS setup. The most reliable route is an Ubuntu 24.04 VM with adequate graphics support, or SSH into a separate Ubuntu 24.04 development computer. WSL2/desktop forwarding and native ROS alternatives have not been tested with this Gazebo/RViz project; use them only if you can troubleshoot graphics and DDS yourself.
- **Raspberry Pi:** hardware integration is unfinished. The Pi should not be treated as a supported place to run this complete simulation. First get the simulation working on Ubuntu, then validate the exact Pi OS, ROS packages, CPU load, and launch composition as a separate task.

Install ROS 2 Jazzy for Ubuntu 24.04 by following the official [Jazzy installation guide](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html), including the desktop variant for RViz. Install Gazebo Harmonic and the ROS/Gazebo integration using the official [Gazebo installation guide](https://gazebosim.org/docs/harmonic/ros_installation/). Use the official instructions rather than mixing ROS distributions or Gazebo releases.

### Set up the workspace (development computer)

Commands below assume a bash-compatible terminal and Ubuntu 24.04. If using zsh, replace `setup.bash` with `setup.zsh`. Install Git, rosdep, and colcon if they are not already present:

```bash
sudo apt update
sudo apt install -y git python3-rosdep python3-colcon-common-extensions
```

Create the workspace and clone both the project and its external rf2o dependency:

```bash
mkdir -p ~/rover_ws/src
cd ~/rover_ws/src
git clone https://github.com/Nico-Carlson/ros_rover.git
git clone -b ros2 https://github.com/MAPIRlab/rf2o_laser_odometry.git
```

`rf2o_laser_odometry` is not included in this repository; it must be a sibling package under the workspace `src` directory. Resolve dependencies and build:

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

From the development computer, use the Pi's account name and address (never put a password in a command or commit it):

```bash
ssh <pi-user>@<pi-ip-address>
```

If local hostname discovery is configured, `ssh <pi-user>@raspberrypi.local` may work instead. To copy a file from the development computer to the Pi:

```bash
scp <local-file> <pi-user>@<pi-ip-address>:~/<destination-name>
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

In RViz, use **2D Goal Pose** for point-to-point navigation. For patrol: press **New Boundary** in the control panel; set RViz Fixed Frame to `map`; use **Publish Point** to click at least three corners and close within 3 m of the first point; wait for `roam` to report that it loaded the boundary; then press **Start Patrol**. **Stop Patrol** cancels the goal. The generated `boundary.yaml` is local runtime data and is git-ignored; do not assume it is tracked.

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
git status --short
git switch -c descriptive-feature-name
colcon build --packages-select rover_bringup
source install/setup.bash
colcon test --packages-select rover_bringup
colcon test-result --all --verbose
```

Use `rover_description` in place of `rover_bringup` for model/world/RViz edits. Run tests that exist for the package you changed; test coverage is limited. Follow the repository's branch/PR conventions below before integrating work.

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

## Known limitations and gotchas

- **No physical control path yet:** Pi bridge and working new ROS-era firmware are not in this repo. Do not connect test commands to motors or treat simulation-only launch files as a real-robot bringup.
- **Unverified hardware:** physical sensor models, pin assignments, lift travel, mounting positions, mass, steering limits, and wiring need direct confirmation. `NOTES.md` marks values and guesses.
- **No reliable real heading source identified:** the simulated IMU is idealized; GPS fusion on real hardware needs a valid heading strategy and testing.
- **Real rover has no wheel encoders:** simulated wheel/joint odometry is not the hardware source. Current localization uses rf2o laser odometry and IMU; hardware behavior is untested.
- **LIDAR blind zone:** the 2D scan misses obstacles below its scan plane. Ultrasonic support is currently simulated; the real sensor-to-ROS path is missing.
- **Failsafe behavior is unfinished:** the simulated Gazebo plugin holds the last velocity command until another arrives. Physical firmware must have an independently tested command-timeout watchdog and emergency-stop behavior before driving.
- **`/scan_filtered` silence:** Nav2's behavior when the gated scan disappears needs explicit testing and safe handling.
- **rf2o can spike or fail in empty scenes:** the covariance gate filters implausible simulated speeds, with placeholder limits. Validate in varied scenes and on the target hardware.
- **Pi performance unknown:** CPU, memory, timing, clean build, and Nav2/rf2o load have not been measured on the Pi.
- **Localization is sensitive to launch order and stale processes:** Nav2 may start before odometry/TF is ready. Check graph, transforms, and lifecycle state before debugging higher layers.
- **SLAM and EKF workflows conflict:** only run one publisher of `map -> odom` at a time.
- Do not change `nav2_params.yaml` by removing blocks based on assumptions; the custom Nav2 launch exists for a reason. Check the launch and parameters together.

## Suggested next steps

Work in this order; keep simulation milestones separate from physical-robot claims.

1. **Every student gets the simulation running.** Follow workstation setup, build dependencies, run `sim_nav`, verify `/scan_filtered`, `/odometry/local`, and Nav2 lifecycle readiness, then try one RViz goal and a drawn boundary.
2. **Choose a small issue and learn the workspace workflow.** Create a descriptive branch, change one package, build it, run the relevant simulation/checks, and open a PR. Keep `NOTES.md` accurate when a status or known issue changes; reserve detailed decisions for `DEVLOG.md`.
3. **Resolve hardware facts before coding the bridge.** Confirm the actual Pi OS/ROS support, ESP32 board variants and pin maps, RC override channel, sensor SKUs, lift travel, battery/power, and physical measurements. Record measured values separately from assumptions.
4. **Design and bench-test the manual/failsafe firmware first.** The devlog's proposed approach is manual control with a physical RC override that remains authoritative if the Pi fails; verify it with wheels off the ground. Add nonblocking communication, link heartbeat, command timeout, motor/brake safe state, and an independent emergency stop before any autonomous motion.
5. **Build the Pi bridge only after interfaces are agreed.** Specify the serial framing, checksum, units, timeouts, topics, and ownership of `cmd_vel`, lift state, and sensor topics. The proposed plain-UART/text protocol is not finalized. Do not invent pin maps or treat old sketches as proven.
6. **Create a hardware launch separate from simulation.** Keep Gazebo bridges, `sim_lift_signal.py`, `gps_covariance.py`, and `us_to_range.py` out of the physical launch. Make missing lift-down/sensor data fail safe; test behavior with deliberately disconnected links.
7. **Measure and tune on recorded data.** Validate IMU/GPS/rf2o timing and covariances, turning radius, speed/stop distance, costmaps, and CPU load. Establish a controlled outdoor test plan and low-speed limits before navigation tests.
8. **Revisit deferred features.** Stuck detection/recovery was deliberately skipped for now. Also address scan-silence behavior, startup parameter loading for the control panel, and the real-world heading source after the basic hardware path is safe.

## Contribution and maintenance workflow

- Keep `main` usable; use one descriptive branch per change, e.g. `hardware-launch` or `scan-timeout`. Do not use phase-number branch names.
- Make small commits as working steps are completed. Push the branch and open a PR for review; do not assume a change was committed without checking `git status`/`git diff`.
- Tag completed milestones before deleting a branch. Existing tags and merged branches are documented in `DEVLOG.md`.
- After source changes, rebuild the affected package because ROS launches the installed copy. Re-source the workspace after each build.
- New executable scripts belong in `src/rover_bringup/scripts/`, must be executable, and must be added to `src/rover_bringup/CMakeLists.txt` for installation.
- After changing the xacro, build `rover_description` before testing it; package lookup resolves installed files. Define xacro properties/macros before use and verify XML remains inside its `<robot>` or `<world>` root.
- Never convert an uncertain measurement or firmware guess into documented fact. Update the quick status in `NOTES.md` and the reasoning/history in `DEVLOG.md` when work changes the project state.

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