import rclpy
from rclpy.node import Node
from turtlesim.msg import Pose
from geometry_msgs.msg import Twist
from my_robot_interfaces.msg import TurtleArray
from my_robot_interfaces.srv import CatchTurtle
from math import atan2, sqrt, pi


class TurtleControllerNode(Node):

    def __init__(self):
        super().__init__("turtle_controller")

        self.pose = None
        self.alive_turtles = []
        self.catching = False

        self.pose_subscriber = self.create_subscription(
            Pose, "/turtle1/pose", self.pose_callback, 10
        )

        self.turtle_subscriber = self.create_subscription(
            TurtleArray, "/alive_turtles",
            self.turtle_array_callback, 10
        )

        self.velocity_publisher = self.create_publisher(
            Twist, "/turtle1/cmd_vel", 10
        )

        self.catch_client = self.create_client(
            CatchTurtle, "/catch_turtle"
        )

        self.timer = self.create_timer(0.01, self.control_loop)

        self.get_logger().info("Turtle Controller Started!")

    def pose_callback(self, msg):
        self.pose = msg

    def turtle_array_callback(self, msg):
        self.alive_turtles = msg.turtles

    def control_loop(self):
        if self.pose is None or not self.alive_turtles:
            self.stop_turtle()
            return

        if self.catching:
            self.stop_turtle()
            return

        target = min(
            self.alive_turtles,
            key=lambda t: sqrt(
                (t.x - self.pose.x)**2 +
                (t.y - self.pose.y)**2
            )
        )

        dx = target.x - self.pose.x
        dy = target.y - self.pose.y
        distance = sqrt(dx**2 + dy**2)

        if distance < 0.5:
            self.catch_turtle(target.name)
            return

        desired_angle = atan2(dy, dx)
        angle_error = desired_angle - self.pose.theta

        while angle_error > pi:
            angle_error -= 2 * pi

        while angle_error < -pi:
            angle_error += 2 * pi

        velocity = Twist()
        velocity.linear.x = min(1.5 * distance, 2.0)
        velocity.angular.z = 4.0 * angle_error

        self.velocity_publisher.publish(velocity)

    def catch_turtle(self, turtle_name):
        if not self.catch_client.service_is_ready():
            return

        request = CatchTurtle.Request()
        request.name = turtle_name

        self.catching = True
        future = self.catch_client.call_async(request)
        future.add_done_callback(self.catch_callback)

        self.get_logger().info(f"Trying to catch {turtle_name}")

    def catch_callback(self, future):
        try:
            response = future.result()

            if response.success:
                self.get_logger().info("Turtle caught successfully!")
            else:
                self.get_logger().info("Catch failed!")

        except Exception as e:
            self.get_logger().error(f"Catch service error: {e}")

        self.catching = False

    def stop_turtle(self):
        self.velocity_publisher.publish(Twist())


def main(args=None):
    rclpy.init(args=args)
    node = TurtleControllerNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
