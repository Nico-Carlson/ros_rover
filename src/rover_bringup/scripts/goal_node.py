#!/usr/bin/env python3
import math

import rclpy
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import Odometry
from rclpy.action import ActionClient
from rclpy.node import Node
from std_msgs.msg import Float64MultiArray

from heading_fit import latlon_to_en, pin_to_odom, step_toward


class GoalNode(Node):
    def __init__(self):
        super().__init__("goal_node")
        self.pin_lat = self.declare_parameter("pin_lat", 0.0).value
        self.pin_lon = self.declare_parameter("pin_lon", 0.0).value
        self.here = None  # rover (x, y) in odom
        self.sent = None  # goal currently being driven to
        self.goal_handle = None
        self.seq = 0  # tells old goals apart from the newest
        self.arrived = False
        self.client = ActionClient(self, NavigateToPose, "navigate_to_pose")
        self.create_subscription(Odometry, "/odometry/local", self.on_odom, 10)
        self.create_subscription(Float64MultiArray, "/heading_state", self.on_state, 10)

    def on_odom(self, msg):
        p = msg.pose.pose.position
        self.here = (p.x, p.y)

    def on_state(self, msg):
        if self.here is None or self.arrived:
            return
        heading, x0, y0, lat0, lon0 = msg.data
        pin_en = latlon_to_en(self.pin_lat, self.pin_lon, lat0, lon0)
        pin = pin_to_odom(pin_en, heading, (x0, y0))

        if math.dist(self.here, pin) < 5.0:  # close enough for GPS
            self.arrived = True
            if self.goal_handle:
                self.goal_handle.cancel_goal_async()
            self.get_logger().info("Arrived at pin")
            return

        target = step_toward(self.here, pin)
        # Only re-send if the target has moved noticeably
        if self.sent and math.dist(target, self.sent) < 3.5:
            return
        if not self.client.server_is_ready():
            self.get_logger().warn("Nav2 not ready")
            return
        self.send(target)

    def send(self, target):
        self.sent = target
        self.seq += 1
        seq = self.seq
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = "odom"
        goal.pose.pose.position.x = target[0]
        goal.pose.pose.position.y = target[1]
        goal.pose.pose.orientation.w = 1.0
        self.get_logger().info(f"Goal x={target[0]:.1f} y={target[1]:.1f}")
        self.future = self.client.send_goal_async(goal)
        self.future.add_done_callback(lambda f: self.on_accept(f, seq))

    def on_accept(self, future, seq):
        handle = future.result()
        if not handle.accepted:
            self.sent = None
            return
        self.goal_handle = handle
        if self.arrived:
            handle.cancel_goal_async()
            return
        self.result_future = handle.get_result_async()
        self.result_future.add_done_callback(lambda f: self.on_done(seq))

    def on_done(self, seq):
        if seq == self.seq:  # newest goal ended, so allow another
            self.sent = None


def main():
    rclpy.init()
    node = GoalNode()
    if node.pin_lat == 0.0:
        node.get_logger().error("Set pin_lat and pin_lon")
        return
    rclpy.spin(node)


if __name__ == "__main__":
    main()
