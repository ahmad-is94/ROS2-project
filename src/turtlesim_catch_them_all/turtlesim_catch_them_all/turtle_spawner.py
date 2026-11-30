import rclpy
from rclpy.node import Node
from turtlesim.srv import Spawn, Kill
from my_robot_interfaces.msg import Turtle, TurtleArray
from my_robot_interfaces.srv import CatchTurtle
import random
from functools import partial


class TurtleSpawnerNode(Node):

    def __init__(self):
        super().__init__("turtle_spawner")

        self.turtle_counter = 0
        self.alive_turtles = []

        self.spawn_client = self.create_client(Spawn, "/spawn")
        self.kill_client = self.create_client(Kill, "/kill")

        self.alive_turtles_publisher = self.create_publisher(
            TurtleArray, "/alive_turtles", 10
        )

        self.catch_service = self.create_service(
            CatchTurtle, "/catch_turtle", self.callback_catch_turtle
        )

        self.spawn_timer = self.create_timer(2.0, self.spawn_new_turtle)

        self.get_logger().info("Turtle Spawner Started!")

    def spawn_new_turtle(self):
        if not self.spawn_client.service_is_ready():
            return

        self.turtle_counter += 1

        request = Spawn.Request()
        request.x = random.uniform(1.0, 10.0)
        request.y = random.uniform(1.0, 10.0)
        request.theta = random.uniform(-3.14, 3.14)
        request.name = f"turtle_{self.turtle_counter}"

        future = self.spawn_client.call_async(request)
        future.add_done_callback(
            partial(self.callback_spawn_turtle,
                    x=request.x, y=request.y, theta=request.theta)
        )

    def callback_spawn_turtle(self, future, x, y, theta):
        try:
            response = future.result()

            turtle = Turtle()
            turtle.name = response.name
            turtle.x = x
            turtle.y = y
            turtle.theta = theta

            self.alive_turtles.append(turtle)
            self.publish_alive_turtles()

            self.get_logger().info(f"Spawned {response.name}")

        except Exception as e:
            self.get_logger().error(f"Spawn failed: {e}")

    def callback_catch_turtle(self, request, response):
        turtle_exists = any(
            turtle.name == request.name for turtle in self.alive_turtles
        )

        if not turtle_exists or not self.kill_client.service_is_ready():
            response.success = False
            return response

        kill_request = Kill.Request()
        kill_request.name = request.name

        future = self.kill_client.call_async(kill_request)
        future.add_done_callback(
            partial(self.callback_kill_turtle, turtle_name=request.name)
        )

        response.success = True
        return response

    def callback_kill_turtle(self, future, turtle_name):
        try:
            future.result()

            self.alive_turtles = [
                turtle for turtle in self.alive_turtles
                if turtle.name != turtle_name
            ]

            self.publish_alive_turtles()
            self.get_logger().info(f"Caught {turtle_name}")

        except Exception as e:
            self.get_logger().error(f"Kill failed: {e}")

    def publish_alive_turtles(self):
        msg = TurtleArray()
        msg.turtles = self.alive_turtles
        self.alive_turtles_publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = TurtleSpawnerNode()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass

    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
