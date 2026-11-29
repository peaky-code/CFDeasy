"""
Where base coordinate objects for geometry are defined (point, path, obstacle, case) and helper function for
path calculation.
As a convention, when referring to objects I will start with a capital letter.
A "Point" refers to a Point object, whereas a "position" refers to a coordinate in 3D space.
"""

# python standard library imports

# to allow for type hints including objects in their own definitions
# (only doing type hints for function definitions rather than strictly throughout)
from __future__ import annotations

import heapq  # for efficient priority queue, heapqueue
from math import sqrt


class Point:
    """Defines a position in space.
    Only integer coordinates as path finding requires a discrete 3D space, i.e. we cannot search every infinitesimal
    position in space, the space must be modelled to be discretely split up.
    """

    def __init__(
        self,
        position: list[int],
        parent: Point = None,
        is_start: bool = False,
        is_end: bool = False,
    ) -> None:
        """position is a list form [x: int, y: int, z: int]
        parent is the Point previous to this one (used in path finding)
        is_start and is_end keeps track if this Point is the start Point or end Point in the geometry setup
        both are initialised to be False to assume an intermediate point by default
        """
        assert (
            len(position) == 3
        ), "coords_helper.Point.__init__: Position must be 3 integers"

        self.position = position
        self.parent = parent
        self.is_start = is_start
        self.is_end = is_end

    def __lt__(self, other) -> bool:
        """Necessary to define for heapq.heappush
        but specific ordering for points of the same cost in heapq does not matter
        so returning a constant False
        """
        return False

    def __repr__(self) -> str:
        """For debugging"""
        return f"Point {self.position}"


class Path:
    """Container class for collections of Point objects"""

    def __init__(self) -> None:
        """Container of points is a list of Point objects, initialised on instantiation to be an empty list"""
        self.points: list[Point] = []

    def add_point(self, point: Point) -> None:
        """Append a Point object to the Path"""
        self.points.append(point)

    def append_path(self, path: Path) -> None:
        """Append all Points of another Path object to this Path's points"""
        self.points += path.points


class Obstacle:
    """Defines a region of space of all positions [x: int, y: int, z: int] such that:
    x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2

    The Obstacle "region" can be referred to as the data structure ((x1, x2), (y1, y2), (z1, z2)) as an easy way of
    keeping track of the volume an Obstacle takes up, although this is not strictly defined in the definition of the
    Object (see gui.py for use of Objects like this)
    """

    def __init__(self, x1: int, x2: int, y1: int, y2: int, z1: int, z2: int) -> None:
        self.x1 = x1
        self.x2 = x2
        self.y1 = y1
        self.y2 = y2
        self.z1 = z1
        self.z2 = z2

    def __repr__(self) -> str:
        """For debugging, displays region"""
        return (
            f"Obstacle {((self.x1, self.x2), (self.y1, self.y2), (self.z1, self.z2))}"
        )


class Case:
    """Container object for the geometry of a CFD case and contains methods to be 'done' to this case, that is, the
    algorithmic turning of the input Points to an overall Path of Points connecting them all.

    Contained information:
        - an input_path which is a Path object which contains the Points inputted via the GUI
        - the overall_path which stores the resulting Path after finishing path finding to form a path between all input
        points
        - the obstacles of this case stored as a list of Obstacle objects
        - the radius of the pipe for this Case
        - the arc radius of all pipe elbows in a Case, which is a constant of twice the pipe radius

    When I refer to the "start Point" or "end Point" I mean the Point where is_start is True and the Point where is_end
    is False respectively.
    """

    def __init__(
        self, input_path: Path, obstacles: list[Obstacle], radius: int
    ) -> None:
        # container of Point objects which were inputted
        self.input_path = input_path

        # container of Point objects created as a result of path finding
        self.overall_path = Path()
        self.obstacles = obstacles  # container of Obstacle objects

        # radius is an integer as the space is modelled to be discrete (see Point class definition)
        self.radius = radius

        # arc radius for all elbows of cases
        self.arc_radius = 2 * radius

    def calculate_path(self) -> None:
        """Algorithm beginning at the start Point of the input_path, executing an A* path finding between each pair
        of Points, amalgamating the formed Path into the overall_path for this Case, and ending at the end Point of the
        input_path.

        Each "pair" of Points considered is referred to as point1 and point2. The first point1 will be the start Point
        and the next point ("next" defined as closest by Euclidean distance) will be point2. After the Path from point1
        to point2 has been calculated, it is appended to the overall_path. Then this point2 becomes the new point1, and
        the next point2 is found. This continues until the penultimate point, then the end Point must be considered
        separately. Here the penultimate Point is point1 and the end Point is point2.
        """

        # copying so actually local, otherwise changes the of the actual input_point attribute of this Case
        # this will serve as a way to keep track of which input Points have been considered, as once they have been
        # used they will be removed from this local copy
        input_points = [point for point in self.input_path.points]

        # in order to account for the pipe radius, rather than keeping track of areas of space that would be
        # covered by the pipe, we increase the size of all obstacles by the pipe radius, so the overall_path
        # calculated is for the central axis line of the pipe, and if this doesn't go through any of these "expanded"
        # obstacles, then the pipe will not go through any obstacles
        self.increase_obstacles_by_radius(self.radius)

        # separate getting start and end point functions for defensive programming so proper error handling can
        # occur if start and end points not defined properly
        # also excluding start and end point as these need to be considered separately, all middle points can be
        # algorithmically sequenced through
        start_point = PathCalculatorHelper.get_start_point(input_points)
        input_points.remove(start_point)
        end_point = PathCalculatorHelper.get_end_point(input_points)
        input_points.remove(end_point)

        # first point1 is the start point
        point1 = start_point

        # while input_points is not empty - when we are finished with a Point and moving on, that Point is removed
        # from the input_points local copy, so when this is empty all Points up to and including the penultimate Point
        # has been considered
        while input_points:
            # get distances to all Points from the current Point (i.e. current point1)
            distanced_points = PathCalculatorHelper.distance_points(
                point1, input_points
            )

            # initialise priority queue, where distance to current Point (point1) is the priority
            # a heapq is a minheap so the Point of lowest distance  to point1 is the highest priority by default
            heapq.heapify(distanced_points)

            # point2 is the closest Point to the current point1, so pop the highest priority Point
            point2 = heapq.heappop(distanced_points)[1]

            # calculate path between point1 and point2 and append this to the Case overall_path
            self.overall_path.append_path(self.a_star(point1, point2))

            # new point1 is old point2
            point1 = point2

            # remove new point1 (that is, the old point2) so the next new input_point considered is the next point2
            # if the current point1 is the start Point, this is fine as it has already been removed from input_points
            input_points.remove(point1)

        # TODO remove but testing bit:
        #   penultimate_input_point = overall_path.points[-1] # breaks program because previous parent is copied over
        #   testing 05/02/2025 if only two input points then this fails so only if more than two input_points

        # do not need to consider final pair of penultimate Point being point1 and end Point being point2 if the only
        # inputs is a start Point and an end Point
        if len(self.input_path.points) == 2:
            # this will only execute if the while loop did not run as if there is only the start and end Point the
            # input_points list would have been empty after the start and end Point were removed
            point1 = self.input_path.points[0]
            point2 = self.input_path.points[1]
            self.overall_path.append_path(self.a_star(point1, point2))

        # in normal cases where there are intermediate points, append the Path between the penultimate and end Point
        # to the overall_path
        else:
            penultimate_input_point = Point(self.overall_path.points[-1].position)
            self.overall_path.append_path(
                self.a_star(penultimate_input_point, end_point)
            )

    def is_position_obstacle(
        self,
        position: list[int],
    ) -> bool:
        """returns True if position is occupied by an obstacle, returns False otherwise"""
        assert (
            len(position) == 3
        ), "coords_helper.Case.is_position_obstacle: Position must be 3 integers"
        for obstacle in self.obstacles:
            if (
                obstacle.x1 <= position[0] <= obstacle.x2
                and obstacle.y1 <= position[1] <= obstacle.y2
                and obstacle.z1 <= position[2] <= obstacle.z2
            ):
                return True

        return False

    def increase_obstacles_by_radius(self, radius: int) -> None:
        """In order to account for the pipe radius, rather than keeping track of areas of space that would be
        covered by the pipe, we increase the size of all obstacles by the pipe radius, so the overall_path
        calculated is for the central axis line of the pipe, and if this doesn't go through any of these "expanded"
        obstacles, then the pipe will not go through any obstacles.

        Should be the case that x1 < x2, y1 < y2 and z1 < z2. This should be ensured during input validation in GUI.
        """
        assert (
            radius > 0
        ), "coords_helper.Case.increase_obstacles_by_radius: radius must be > 0"
        assert isinstance(
            radius, int
        ), "coords_helper.Case.increase_obstacles_by_radius: radius must be an int"
        for obstacle in self.obstacles:
            assert (
                obstacle.x1 < obstacle.x2
                and obstacle.y1 < obstacle.y2
                and obstacle.z1 < obstacle.z2
            ), f"coords_helper.Case.increase_obstacles_by_radius: x1 < x2, y1 < y2 and z1 < z2 not met for obstacle {obstacle}. GUI should have caught this."

            obstacle.x1 -= radius
            obstacle.x2 += radius
            obstacle.y1 -= radius
            obstacle.y2 += radius
            obstacle.z1 -= radius
            obstacle.z2 += radius

    def a_star(
        self,
        start_point: Point,
        end_point: Point,
    ) -> Path:
        """The A* path finding algorithm. Takes two input points and returns a Path object containing all Points of the
        calculated shortest path between them, avoiding all obstacles.

        Raises ValueError if path not found
        """

        # priority queue initialising with (priority, point) of (0, start_position)
        # priority being "cost" determined by heuristic value, but initially 0 for start point
        queue = []
        heapq.heapify(queue)
        heapq.heappush(queue, (0, start_point))

        visited = (
            set()
        )  # set containing all visited points, using a set as lookup is O(1) on average

        # dictionary of positions and the costs to get to them
        # using a dictionary as lookup is usually O(1)
        # dictionary of tuples because tuples are more efficient that lists, and we don't need the items to be mutable
        costs = {tuple(start_point.position): 0}

        while queue:
            # pop the point with the highest priority (lowest cost)
            _, current_point = heapq.heappop(queue)

            # TODO remove testing bit
            #   testing 29-01-2025
            #   don't put a_star's point 1 on the path to be appended to overall_path UNLESS it is a start_position==True
            #   otherwise between every input_point where one a_star ends and the other starts you get the point duplicated
            #   on the overall_path which messes up the meshing
            #   solution: don't add start_position every time but insert it into start if it's a start_position

            if current_point.position == end_point.position:
                # if finished A*, i.e. got to end point then
                # form the input_path working backwards using parents of Points
                path = Path()
                while current_point.parent is not None:
                    # stop when you get to start_position (start_position's parent is None)
                    path.add_point(current_point)
                    current_point = current_point.parent

                # reverse list so it goes from start_position to end_position, as when they were all appending we were working
                # from end_position to start_position
                path.points = path.points[::-1]
                if start_point.is_start:
                    path.points.insert(0, start_point)
                print(f"visited {len(visited)}")

                return path

            # regular case where we're not at the end point:
            visited.add(tuple(current_point.position))  # mark current as visited

            # consider all 26 other_points surrounding current_point (think of a 3x3x3 cube of unit cubes, we are at the
            # central cube and the rest are neighbouring)
            # list of tuples where each tuple is ([x, y, z], distance), considering every neighbouring [x, y, z]
            # this is done by considering every possible +-1 for each x, y and z (except a change of 0, 0, 0)
            # dx, dy, dz denoting a change in x, y, or z respectively
            neighbouring_positions = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        # skip the current point, i.e. the centre of the 3x3x3 cube of unit cubes
                        if (dx, dy, dz) != (0, 0, 0):
                            position = [
                                current_point.position[0] + dx,
                                current_point.position[1] + dy,
                                current_point.position[2] + dz,
                            ]
                            distance = sqrt(dx**2 + dy**2 + dz**2)
                            neighbouring_positions.append((position, distance))

            # iterate through neighbouring_positions, disregard if:
            #   - visited
            #   - obstacle
            #   - the already calculated cost to that position is less than the cost from the current point
            for neighbouring_position, distance in neighbouring_positions:

                if tuple(neighbouring_position) in visited or self.is_position_obstacle(
                    neighbouring_position
                ):
                    continue  # visited or obstacle

                # see PathCalculatorHelper.distance_points() for details, but sqrt(2) or sqrt(3) for diagonals must
                # be considered for the neighbours when considering a 3D space.
                cost_considering_varying_neighbour_distance = (
                    costs[tuple(current_point.position)] + distance
                )
                # if point is being considered for the first time or if the currently calculated cost from start to that
                # neighbour is less than what's currently stored for it
                # if this condition isn't met then the point is ignored, and we go to the next in the queue
                if (
                    tuple(neighbouring_position) not in costs
                    or cost_considering_varying_neighbour_distance
                    < costs[tuple(neighbouring_position)]
                ):

                    # update cost for current position if a better one has been found
                    costs[tuple(neighbouring_position)] = (
                        cost_considering_varying_neighbour_distance
                    )

                    # calculate total cost to current position (heuristic + potential sqrt(2) or sqrt(3) depending on
                    # which neighbour in the considered 3x3x3 cube of unit cubes)
                    total_cost = (
                        PathCalculatorHelper.heuristic(
                            tuple(neighbouring_position), tuple(end_point.position)
                        )
                        + cost_considering_varying_neighbour_distance
                    )

                    # create new Point and enqueue it
                    neighbour_point = Point(neighbouring_position, current_point)
                    heapq.heappush(queue, (total_cost, neighbour_point))

        raise ValueError(
            f"coords_helper.Case.a_star: Path not found between {start_point} and {end_point}"
        )


class PathCalculatorHelper:
    """Collection of helper functions for use in path finding calculation

    They are static because they are independent of the current Case, therefore this is a separate collection of
    these static methods.
    """

    @staticmethod
    def heuristic(
        current_position: tuple[int, int, int], goal_position: tuple[int, int, int]
    ) -> float:
        """Given two positions (as tuples for faster, more efficient calculation), calculate the Manhattan distance
        between them.

        This is to be used as a heuristic method for the A* pathfinding algorithm to determine the general direction
        the path should go in, so as to not waste time exploring every possible direction.

        Usually Point objects would be considered rather than positions, but the heuristic is calculated for positions
        being considered to become Points, rather than instantiated Points. Therefore, the parameters are positions.
        """

        # Manhattan heuristic, standard mathematical formula:
        # |x_2 - x_1| + |y_2 - y_1| + |z_2 - z_1|
        return sum(
            abs(coord_2 - coord_1)
            for coord_2, coord_1 in zip(goal_position, current_position)
        )

    @staticmethod
    def euclidean_distance(current_point: Point, goal_point: Point) -> float:
        """Calculates Euclidean distance between two Point's positions"""
        return sqrt(  # math.sqrt()
            (
                ((goal_point.position[0] - current_point.position[0]) ** 2)
                + ((goal_point.position[1] - current_point.position[1]) ** 2)
                + ((goal_point.position[2] - current_point.position[2]) ** 2)
            )
        )

    @staticmethod
    def get_start_point(input_points: list[Point]) -> Point:
        """Given a list of points, return Point where is_start is True"""
        potential_start_points = []
        for point in input_points:
            if point.is_start:
                potential_start_points.append(point)
        if len(potential_start_points) > 1:
            raise ValueError(
                "coords_helper.PathCalculatorHelper.get_start_point: multiple start points - this should never happen"
            )
        elif len(potential_start_points) == 0:
            raise LookupError(
                "coords_helper.PathCalculatorHelper.get_start_point: no start point found"
            )
        else:
            return potential_start_points[0]

    @staticmethod
    def get_end_point(input_points: list[Point]) -> Point:
        """Given a list of points, return Point where is_end is True"""
        potential_end_points = []
        for point in input_points:
            if point.is_end:
                potential_end_points.append(point)
        if len(potential_end_points) > 1:
            raise ValueError(
                "coords_helper.PathCalculatorHelper.get_end_point: Multiple end points - this should never happen"
            )
        elif len(potential_end_points) == 0:
            raise LookupError(
                "coords_helper.PathCalculatorHelper.get_end_point: no end point found"
            )
        else:
            return potential_end_points[0]

    @staticmethod
    def distance_points(
        current_point: Point, other_points: list[Point]
    ) -> list[tuple[float, Point]]:
        """Given a Point (current_point) and a list of other Points (other_points), return the data structure of a list
        of tuples, where each tuple is (distance, Point) where distance is the Euclidean distance between the
        current_point and the Point which is the second item in that pair.

        Therefore returned value takes form [(distance, Point), (distance, Point), ... ]

        This can then be turned into a priority queue (implemented as a heapq) where the distance serves as the priority
        and the Point as the Point in the queue. This is used for Case.calculate_path() to find next Point to consider
        as point2.
        """

        # copying so other_points is actually local, otherwise any changes also change input_points in calculate_path()
        # TODO ^ from testing
        local_other_points = [point for point in other_points]

        # effectively a partial function application, defining a function euclidean_distance_map_helper(point) that
        # takes a Point object and returns the euclidean distance from the current_point (the Point given as argument
        # to distance_points()) to that given Point by fixing current_point
        euclidean_distance_map_helper = (
            lambda point: PathCalculatorHelper.euclidean_distance(current_point, point)
        )

        # remove start and end point
        try:
            start_point = PathCalculatorHelper.get_start_point(local_other_points)
            local_other_points.remove(start_point)
        except LookupError:
            pass  # if already removed
        try:
            end_point = PathCalculatorHelper.get_end_point(local_other_points)
            local_other_points.remove(end_point)
        except LookupError:
            pass  # if already removed

        # list of distances from current_point to all other points
        distances = list(map(euclidean_distance_map_helper, local_other_points))

        # list of tuples where each tuple is (distance to other point from current point, the other point)
        distanced_points = list(zip(distances, local_other_points))

        print(
            f"path_calculator.distance_points: current point: {current_point.position}"
        )

        return distanced_points  # list of tuples of (distance, point) to be turned into a minheap priority queue
