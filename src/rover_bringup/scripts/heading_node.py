#!/usr/bin/env python3
import math

import rclpy
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import NavSatFix
from std_msgs.msg import Float32
from std_msgs.msg import Float64MultiArray

from heading_fit import fit_heading, latlon_to_en


class HeadingNode(Node):
    def __init__(self):
        super().__init__("heading_node")
        self.odom = None  # latest (x, y)
        self.start = None  # (x, y, lat, lon)
        self.last = (0.0, 0.0)  # odom displacement of the last pair
        self.pairs = []
        self.create_subscription(Odometry, "/odometry/local", self.on_odom, 10)
        self.create_subscription(
            NavSatFix, "/gps/fix", self.on_gps, qos_profile_sensor_data
        )
        self.pub = self.create_publisher(Float32, "/heading_estimate", 10)
        self.state_pub = self.create_publisher(Float64MultiArray, "/heading_state", 10)

    def on_odom(self, msg):
        p = msg.pose.pose.position
        self.odom = (p.x, p.y)

    def on_gps(self, msg):
        if self.odom is None:
            return
        if self.start is None:
            self.start = (*self.odom, msg.latitude, msg.longitude)
            return
        x0, y0, lat0, lon0 = self.start
        moved = (self.odom[0] - x0, self.odom[1] - y0)
        # Only add a pair after another meter, so sitting still adds no votes
        if math.dist(moved, self.last) >= 1.0:
            self.last = moved
            self.pairs.append(
                (moved, latlon_to_en(msg.latitude, msg.longitude, lat0, lon0))
            )
        angle = math.degrees(fit_heading(self.pairs))
        self.pub.publish(Float32(data=angle))
        # heading (rad), start x, start y, start lat, start lon
        self.state_pub.publish(
            Float64MultiArray(data=[math.radians(angle), *self.start])
        )


def main():
    rclpy.init()
    rclpy.spin(HeadingNode())


if __name__ == "__main__":
    main()
