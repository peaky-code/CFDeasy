"""
All database (db) interaction happens with the functions and methods defined here
i.e. all sqlite3 commands only happen in this module
"""

# python standard library imports
import sqlite3
import os


def sql_execute(
    command: str, params: tuple = (), return_value: bool = False
) -> None | list:
    """Safe execution of an sql command.

    Parameters must be a tuple. A tuple of one item is written (item,)

    If return_value given as True, will return a list of tuples, where each tuple is the values of that row. If the row
    is just one value, be careful that it will be a tuple of length 1.
    """

    db_path = os.path.abspath(
        os.path.join(os.getcwd(), "..", "data.db")
    )  # parameterised path
    connection = sqlite3.connect(db_path)
    cursor = connection.cursor()
    cursor.execute(command, params)
    if return_value:
        result = cursor.fetchall()
        connection.commit()
        cursor.close()
        connection.close()
        return result
    connection.commit()
    cursor.close()
    connection.close()


def init_db() -> None:
    """Initialises the database and creates all tables, only if it doesn't already exist (so for first time use of the
    program).
    """
    db_path = os.path.abspath(
        os.path.join(os.getcwd(), "..", "data.db")
    )  # parameterised path
    if os.path.exists(db_path):
        print("Database already exists")
        return

    # create cases table
    sql_execute(
        """
    CREATE TABLE Cases(
    case_id INTEGER PRIMARY KEY,
    selected INTEGER DEFAULT 0, -- bool
    radius INTEGER,
    description TEXT DEFAULT ''
    );"""
    )

    # create obstacles table
    sql_execute(
        """
    CREATE TABLE Obstacles(
    case_id INTEGER,
    obstacle_id INTEGER,
    x1 INTEGER,
    x2 INTEGER,
    y1 INTEGER,
    y2 INTEGER,
    z1 INTEGER,
    z2 INTEGER,
    PRIMARY KEY (case_id, obstacle_id),
    FOREIGN KEY (case_id) REFERENCES Cases(case_id)
    );"""
    )

    # create points table
    sql_execute(
        """
    CREATE TABLE Points(
    case_id INTEGER NOT NULL,
    point_id INTEGER NOT NULL,
    x INTEGER,
    y INTEGER,
    z INTEGER,
    is_start INTEGER DEFAULT 0, -- bool
    is_end INTEGER DEFAULT 0, -- bool
    PRIMARY KEY (case_id, point_id),
    FOREIGN KEY (case_id) REFERENCES Cases(case_id)
    );"""
    )

    # create output table
    sql_execute(
        """
    CREATE TABLE Output(
    case_id INTEGER PRIMARY KEY,
    output_path TEXT,
    FOREIGN KEY (case_id) REFERENCES Cases(case_id)
    );"""
    )

    print("database initialised")


class IDHelper:
    """To help with the id for an item (i.e. a point or obstacle) within a case.

    By this I mean that for the one case, as points are created they must have id 0, then 1, 2, etc... but all must have
    the same case_id. If none of the specified item (point or obstacle) exist, then it must have an id of 0, but if
    there are pre-existing points or obstacles in that case, the new item's case id should be the next integer.
    """

    @staticmethod
    def get_point_id() -> tuple[int, int]:
        """Calculates correct point_id for a new point in the currently selected case.

        Returns (case_id, point_id) for easy insertion into a table.
        """
        item_id = 0
        CASE_ID = CaseHandler().get_current_case()
        existing_points = sql_execute(
            """
        SELECT point_id 
        FROM Points 
        WHERE case_id = ?;
        """,
            (CASE_ID,),
            return_value=True,
        )
        if len(existing_points) > 0:
            # if there is at least one pre-existing point in the currently selected case
            # existing_points is a list of tuples, each tuple is of length one. So iteration through all item[0]'s
            # of the items (tuples) in existing_points necessary
            item_id = max(item[0] for item in existing_points) + 1
        return CASE_ID, item_id

    @staticmethod
    def get_obstacle_id() -> tuple[int, int]:
        """Calculates correct obstacle_id for a new obstacle in the currently selected case.

        Returns (case_id, obstacle_id) for easy insertion into a table.
        """
        item_id = 0
        CASE_ID = CaseHandler().get_current_case()
        existing_obstacles = sql_execute(
            """
        SELECT obstacle_id 
        FROM Obstacles 
        WHERE case_id = ?;
        """,
            (CASE_ID,),
            return_value=True,
        )
        if len(existing_obstacles) > 0:
            # if there is at least one pre-existing obstacle in the currently selected case
            # existing_obstacles is a list of tuples, each tuple is of length one. So iteration through all item[0]'s
            # of the items (tuples) in existing_points necessary
            item_id = max(item[0] for item in existing_obstacles) + 1
        return CASE_ID, item_id


class PointHandler:
    """Collection of static methods to handle points in the database"""

    @staticmethod
    def add_point(
        position: tuple[int, int, int] | list[int], is_start: bool, is_end: bool
    ) -> None:
        """Add a point to the database, for the currently selected case

        Must give position in form (x, y, z) or [x, y, z], is_start and is_end

        If point already exists, raises ValueError.
        """
        assert len(position) == 3, "Position must be 3 integers"
        assert all(
            isinstance(i, int) for i in position
        ), "Position coordinates must be integers"
        try:
            CASE_ID, POINT_ID = IDHelper.get_point_id()
            sql_execute(
                """
            INSERT INTO Points (case_id, point_id, x, y, z, is_start, is_end) 
            VALUES (?, ?, ?, ?, ?, ?, ?);""",
                (
                    CASE_ID,
                    POINT_ID,
                    position[0],
                    position[1],
                    position[2],
                    int(is_start),
                    int(is_end),
                ),
            )
            print(
                f"new point defined {position}, case_path {CASE_ID}, id {POINT_ID}, start-end {is_start}-{is_end}"
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                "db_helper.PointHandler.add_point: point already exists in database - GUI should have handled this"
            )

    @staticmethod
    def delete_point(point_id: int) -> None:
        """Delete a point in the database from the currently selected case, given a point's point_id

        If point does not exist, raises ValueError.
        """
        assert (
            point_id >= 0
        ), "db_helper.PointHandler.delete_point: point_id must be >= 0"
        CASE_ID = CaseHandler().get_current_case()

        points_with_given_id = sql_execute(
            """
        SELECT point_id
        FROM Points
        WHERE case_id = ? and point_id = ?;""",
            (
                CASE_ID,
                point_id,
            ),
            return_value=True,
        )
        if not points_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.PointHandler.delete_point: no points with given id - this should not happen"
            )

        sql_execute(
            """
            DELETE FROM Points 
            WHERE case_id = ? and point_id = ?;""",
            (CASE_ID, point_id),
        )

        print(f"removed point {point_id} from case {CASE_ID}")

    @staticmethod
    def get_point_id_from_position(position: tuple[int, int, int] | list[int]) -> int:
        """For the currently selected case, given a position in form (x, y, z) or [x, y, z], return the point_id of the
        point with that position if it exists.

        If the point not found in database, raises ValueError.
        """
        assert (
            len(position) == 3
        ), "db_helper.PointHandler.get_point_id_from_position: Position must be 3 integers"
        x, y, z = position
        CASE_ID = CaseHandler().get_current_case()
        point_id = sql_execute(
            """
        SELECT point_id FROM Points 
        WHERE(case_id = ? and x = ? and y = ? and z = ? );""",
            (CASE_ID, x, y, z),
            return_value=True,
        )
        if not point_id:  # i.e. if empty
            raise ValueError(
                "db_helper.PointHandler.get_point_id_from_position: point not found"
            )

        print(f"point_id: {point_id}")

        return point_id[0][0]  # [0][0] because in form [(point_id,)]

    @staticmethod
    def update_point_is_start(point_id: int, new_is_start: bool) -> None:
        """Update the is_start value for a point's entry in the database for the currently selected case, given its
        point_id.

        If the point does not exist, raises ValueError.
        """
        assert (
            point_id >= 0
        ), "db_helper.PointHandler.update_point_is_start: point_id must be >= 0"
        CASE_ID = CaseHandler().get_current_case()

        points_with_given_id = sql_execute(
            """
        SELECT point_id
        FROM Points
        WHERE case_id = ? and point_id = ?;""",
            (
                CASE_ID,
                point_id,
            ),
            return_value=True,
        )
        if not points_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.PointHandler.update_point_is_start: no points with given id - this should not happen"
            )

        sql_execute(
            """
        UPDATE Points 
        SET is_start = ? 
        WHERE case_id = ? and point_id = ?;""",
            (new_is_start, CASE_ID, point_id),
        )

        print(f"updated is_start of point ID {point_id} to {new_is_start}")

    @staticmethod
    def update_point_is_end(point_id: int, new_is_end: bool) -> None:
        """Update the is_end value for a point's entry in the database for the currently selected case, given its
        point_id.

        If the point does not exist, raises ValueError.
        """
        assert (
            point_id >= 0
        ), "db_helper.PointHandler.update_point_is_start: point_id must be >= 0"
        CASE_ID = CaseHandler().get_current_case()

        points_with_given_id = sql_execute(
            """
        SELECT point_id
        FROM Points
        WHERE case_id = ? and point_id = ?;""",
            (
                CASE_ID,
                point_id,
            ),
            return_value=True,
        )
        if not points_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.PointHandler.update_point_is_end: no points with given id - this should not happen"
            )

        sql_execute(
            """
        UPDATE Points 
        SET is_end = ? 
        WHERE case_id = ? and point_id = ?;""",
            (new_is_end, CASE_ID, point_id),
        )

        print(f"updated is_end of point ID {point_id} to {new_is_end}")

    @staticmethod
    def update_point_position(
        point_id: int, new_position: tuple[int, int, int] | list[int]
    ) -> None:
        """Update a point's position in the database for currently selected case, given a point_id and a new position
        for that point.

        New position can be (x, y, z) or [x, y, z].

        If point does not exist, raises ValueError.
        """
        assert (
            point_id >= 0
        ), "db_helper.PointHandler.update_point_position: point_id must be >= 0"
        assert (
            len(new_position) == 3
        ), "db_helper.PointHandler.update_point_position: New position must be 3 integers"
        CASE_ID = CaseHandler().get_current_case()
        x, y, z = new_position
        points_with_given_id = sql_execute(
            """
        SELECT point_id
        FROM Points
        WHERE case_id = ? and point_id = ?;""",
            (
                CASE_ID,
                point_id,
            ),
            return_value=True,
        )
        if not points_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.PointHandler.update_point_position: no points with given id - this should not happen"
            )

        sql_execute(
            """
        UPDATE Points
        SET x = ?, y = ?, z = ?
        WHERE case_id = ? and point_id = ?;""",
            (x, y, z, CASE_ID, point_id),
        )

        print(f"updated position of point ID {point_id} to {new_position}")


class ObstacleHandler:
    """Collection of static methods to handle obstacles in the database"""

    @staticmethod
    def add_obstacle(x1: int, x2: int, y1: int, y2: int, z1: int, z2: int) -> None:
        """Add a new obstacle in the database for the currently selected case.

        If obstacle already exists, raises ValueError."""
        assert all(
            isinstance(i, int) for i in [x1, x2, y1, y2, z1, z2]
        ), "Region bounds must be integers"
        CASE_ID, OBSTACLE_ID = IDHelper.get_obstacle_id()

        obstacles_with_given_region = sql_execute(
            """
        SELECT x1, x2, y1, y2, z1, z2
        FROM Obstacles
        WHERE case_id = ? and x1 = ? and x2 = ? and y1 = ? and y2 = ? and z1 = ? and z2 = ?;""",
            (CASE_ID, x1, x2, y1, y2, z1, z2),
            return_value=True,
        )
        if obstacles_with_given_region:  # i.e. if list not empty
            raise ValueError(
                "db_helper.ObstacleHandler.add_obstacle: obstacle already exists in database"
            )

        sql_execute(
            """
        INSERT INTO Obstacles (case_id, obstacle_id, x1, x2, y1, y2, z1, z2)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?);""",
            (
                CASE_ID,
                OBSTACLE_ID,
                x1,
                x2,
                y1,
                y2,
                z1,
                z2,
            ),
        )

        print(
            f"obstacle (({x1}, {x2}), ({y1}, {y2}), ({z1}, {z2})) added. case_id: {CASE_ID}, obstacle_id {OBSTACLE_ID}"
        )

    @staticmethod
    def delete_obstacle(obstacle_id: int) -> None:
        """Delete an obstacle in the database from the currently selected case, given an obstacle's obstacle_id.

        If obstacle does not exist in database, raises ValueError.
        """
        assert (
            obstacle_id >= 0
        ), "db_helper.ObstacleHandler.delete_obstacle: obstacle_id must be >= 0"
        CASE_ID = CaseHandler.get_current_case()
        obstacles_with_given_id = sql_execute(
            """
        SELECT obstacle_id
        FROM Obstacles
        WHERE case_id = ? and obstacle_id = ?;""",
            (
                CASE_ID,
                obstacle_id,
            ),
            return_value=True,
        )
        if not obstacles_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.ObstacleHandler.delete_obstacle: no obstacles with given id - this should not happen"
            )

        sql_execute(
            """
            DELETE FROM Obstacles 
            WHERE case_id = ? and obstacle_id = ?;""",
            (CASE_ID, obstacle_id),
        )

        print(f"removed obstacle with id {obstacle_id} from case {CASE_ID}")

    @staticmethod
    def update_obstacle_region(
        obstacle_id: int,
        new_region: tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
    ) -> None:
        """Update an obstacle in the database for the currently selected case, given its region

        An obstacle's region is in the form ((x1, x2), (y1, y2), (z1, z2))

        If obstacle does not exist in database, raises ValueError.
        """
        assert (
            obstacle_id >= 0
        ), "db_helper.ObstacleHandler.update_obstacle_region: obstacle_id must be >= 0"
        CASE_ID = CaseHandler.get_current_case()
        (x1, x2), (y1, y2), (z1, z2) = new_region

        obstacles_with_given_id = sql_execute(
            """
        SELECT obstacle_id
        FROM Obstacles
        WHERE case_id = ? and obstacle_id = ?;""",
            (
                CASE_ID,
                obstacle_id,
            ),
            return_value=True,
        )
        if not obstacles_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.ObstacleHandler.update_obstacle_region: no obstacles with given id - this should not happen"
            )

        sql_execute(
            """
        UPDATE Obstacles
        SET x1 = ?, x2 = ?, y1 = ?, y2 = ?, z1 = ?, z2 = ?
        WHERE case_id = ? and obstacle_id = ?;
        """,
            (
                x1,
                x2,
                y1,
                y2,
                z1,
                z2,
                CASE_ID,
                obstacle_id,
            ),
        )

        print(f"updated obstacle ID {obstacle_id} region to {new_region}")

    @staticmethod
    def get_obstacle_id_from_region(
        obstacle_region: tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
    ) -> int:
        """For the currently selected case, given a region in form ((x1, x2), (y1, y2), (z1, z2)), return the obstacle_id of the
        obstacle with that region if it exists.

        If the obstacle is not found in database, raises ValueError.
        """
        CASE_ID = CaseHandler().get_current_case()
        (x1, x2), (y1, y2), (z1, z2) = obstacle_region
        obstacle_id = sql_execute(
            """
        SELECT obstacle_id FROM Obstacles
        WHERE case_id = ?
        and x1 = ?
        and x2 = ?
        and y1 = ?
        and y2 = ?
        and z1 = ?
        and z2 = ?;""",
            (
                CASE_ID,
                x1,
                x2,
                y1,
                y2,
                z1,
                z2,
            ),
            return_value=True,
        )
        if not obstacle_id:
            raise ValueError(
                "db_helper.ObstacleHandler.get_obstacle_id_from_region: obstacle not found"
            )

        print(f"obstacle_id: {obstacle_id}")
        return obstacle_id[0][0]  # because in form [(obstacle_id,)]


class CaseHandler:
    """Collection of static methods to handle Cases in the database"""

    @staticmethod
    def add_case(case_id: int) -> None:
        """Add a case to the database, given a case_id

        If case already exists in database, raises ValueError.
        """
        assert case_id > 0 and isinstance(
            case_id, int
        ), "db_helper.CaseHandler.add_case: invalid case_id"
        try:
            sql_execute(
                """
            INSERT INTO Cases (case_id)
            VALUES (?);""",
                (case_id,),
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                "db_helper.CaseHandler.add_case: case_id already exists in database"
            )
        print(f"added case {case_id}")

    @staticmethod
    def select_case(case_id: int) -> None:
        """Mark case as selected in database

        If case does not exist in database, raises ValueError.
        """
        assert case_id > 0 and isinstance(
            case_id, int
        ), "db_helper.CaseHandler.select_case: invalid case_id"
        CaseHandler.deselect_all()  # deselect all to ensure there is only ever one selected at a time
        cases_with_given_id = sql_execute(
            """
        SELECT case_id
        FROM cases
        WHERE case_id = ?;""",
            (case_id,),
            return_value=True,
        )
        if not cases_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.CaseHandler.select_case: no cases with given id - this should not happen"
            )

        sql_execute(
            """
        UPDATE Cases 
        SET selected = 1 
        WHERE case_id = ?;""",
            (case_id,),
        )

        print(f"selected case {case_id}")

    @staticmethod
    def deselect_all() -> None:
        """Marks all cases in database as not selected in database, i.e. their selected value is set to False (0)"""
        sql_execute(
            """
        UPDATE Cases
        SET selected = 0;"""
        )
        print("deselected all cases")

    @staticmethod
    def get_all_cases_and_descriptions() -> list[tuple[int, str]]:
        """Returns list of all existing cases' case_id's and descriptions from the database.

        In form of a list of tuples, where each tuple is a pair of values (case_id: int, description: str)
        """
        case_ids_and_descriptions = sql_execute(
            """
            SELECT case_id, description 
            FROM Cases;""",
            return_value=True,
        )
        return case_ids_and_descriptions

    @staticmethod
    def get_current_case() -> int:
        """Returns case_id from the database of currently selected case, raises ValueError if multiple cases
        are selected"""
        selected_cases = sql_execute(
            """
            SELECT case_id 
            FROM Cases 
            WHERE selected = 1;""",
            return_value=True,
        )

        if len(selected_cases) > 1:
            raise ValueError(
                "more than one case selected - GUI should have handled this"
            )
        elif not selected_cases:
            raise LookupError("no case selected")
        else:
            return selected_cases[0][0]  # because in form e.g. [(1,)] for case_id of 1

    @staticmethod
    def get_current_case_points() -> list[tuple[int, int, int, bool, bool]]:
        """Returns the information from the database of all the points of the currently selected case.

        In the form of a list of tuples, where each tuple is the information of each point.
        Each tuple's data is structured (x: int, y: int, z: int, is_start: bool, is_end: bool)
        """
        CASE_ID = CaseHandler.get_current_case()
        input_points = sql_execute(
            """
        SELECT x, y, z, is_start, is_end 
        FROM Points 
        WHERE case_id = ? 
        ORDER BY point_id;""",
            (CASE_ID,),
            return_value=True,
        )

        # change is_start and is_end ints to bools
        result = []
        for point in input_points:
            position = [point[0], point[1], point[2]]
            start_end = [bool(point[3]), bool(point[4])]
            new_point = position + start_end
            result.append(new_point)
        return result

    @staticmethod
    def get_current_case_obstacles() -> list[tuple[int, int, int, int, int, int]]:
        """Returns the information from the database of all the obstacles of the currently selected case.

        In the form of a list of tuples, where each tuples is (x1, x2, y1, y2, z1, z2), that is, the flattened region
        of the obstacle.
        """
        CASE_ID = CaseHandler.get_current_case()
        obstacles = sql_execute(
            """
            SELECT x1, x2, y1, y2, z1, z2
            FROM Obstacles
            WHERE case_id = ?;""",
            (CASE_ID,),
            return_value=True,
        )
        print(f"current case obstacles: {obstacles}")
        return obstacles  # in form [(x1, x2, y1, y2, z1, z2), (x1,x2,y1...

    @staticmethod
    def get_current_case_radius() -> int:
        """Returns the radius of the currently selected case."""
        CASE_ID = CaseHandler.get_current_case()
        radius = sql_execute(
            """SELECT radius
             FROM Cases
            WHERE case_id = ?;""",
            (CASE_ID,),
            return_value=True,
        )
        if len(radius) > 1:
            raise ValueError(
                "db_helper.CaseHandler.get_current_case_radius: multiple radii? - this should never happen"
            )
        return radius[0][0]  # in form [(radius,)]

    @staticmethod
    def edit_case_description(case_id: int, new_description: str) -> None:
        """Edit the description of a case in the database, given its case_id.

        Raises ValueError if case doesn't exist.
        """
        assert case_id > 0 and isinstance(
            case_id, int
        ), "db_helper.CaseHandler.edit_case_description_button_press: invalid case_id"

        cases_with_given_id = sql_execute(
            """
        SELECT case_id
        FROM cases
        WHERE case_id = ?;""",
            (case_id,),
            return_value=True,
        )
        if not cases_with_given_id:  # i.e. if empty
            raise ValueError(
                "db_helper.CaseHandler.edit_case_description: no cases with given id - this should not happen"
            )

        sql_execute(
            """
            UPDATE Cases
             SET description = ?
             WHERE case_id = ?;""",
            (
                new_description,
                case_id,
            ),
        )

        print(f"updated case {case_id} description to {new_description}")

    @staticmethod
    def delete_case(case_id: int) -> None:
        """Delete a case from the database, given its case_id. Also removes any information related to that case in all
        other tables.
        """
        assert case_id > 0 and isinstance(
            case_id, int
        ), "db_helper.CaseHandler.delete_case_button_press: invalid case_id"
        print("before deletion")
        print(
            sql_execute(
                """
                SELECT 
                    Cases.*, 
                    Points.*, 
                    Obstacles.*, 
                    Output.*
                FROM 
                    Cases
                    LEFT JOIN Points ON Cases.case_id = Points.case_id
                    LEFT JOIN Obstacles ON Cases.case_id = Obstacles.case_id
                    LEFT JOIN Output ON Cases.case_id = Output.case_id
                WHERE Cases.case_id = ?;
                """,
                (case_id,),
                return_value=True,
            )
        )

        # delete all information relating to that case from all tables
        try:
            sql_execute(
                """
            DELETE FROM Obstacles 
            WHERE case_id = ?;""",
                (case_id,),
            )
            sql_execute(
                """
            DELETE FROM Points 
            WHERE case_id = ?;""",
                (case_id,),
            )
            sql_execute(
                """
            DELETE FROM Output 
            WHERE case_id = ?;""",
                (case_id,),
            )
            sql_execute(
                """
            DELETE FROM Cases 
            WHERE case_id = ?;""",
                (case_id,),
            )
        except sqlite3.IntegrityError as exception:
            raise ValueError(
                "db_helper.CaseHandler.delete_case_button_press: case deletion failed"
            ) from exception

        print("after deletion")
        print(
            sql_execute(
                """
                SELECT 
                    Cases.*, 
                    Points.*, 
                    Obstacles.*, 
                    Output.*
                FROM 
                    Cases
                    LEFT JOIN Points ON Cases.case_id = Points.case_id
                    LEFT JOIN Obstacles ON Cases.case_id = Obstacles.case_id
                    LEFT JOIN Output ON Cases.case_id = Output.case_id
                WHERE Cases.case_id = ?;
                """,
                (case_id,),
                return_value=True,
            )
        )
        print(f"finished deleted case {case_id}")

    @staticmethod
    def set_case_radius(case_id: int, radius: int) -> None:
        """Sets the pipe radius for the case in the database.

        Raises ValueError if case doesn't exist.
        """
        assert case_id > 0 and isinstance(
            case_id, int
        ), "db_helper.CaseHandler.set_case_radius: invalid case_id"
        assert radius > 0 and isinstance(
            radius, int
        ), "db_helper.CaseHandler.set_case_radius: radius must be an int > 0"
        try:
            sql_execute(
                """
                UPDATE Cases
                SET radius = ?
                WHERE case_id = ?;""",
                (radius, case_id),
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                "db_helper.CaseHandler.set_case_radius: case of given id doesn't exist in database"
            )
        print(f"updated case {case_id} radius to {radius}")


# TODO actually delete
# @staticmethod
# def path_been_calculated() -> bool:
#     """Returns True if the currently selected case has had its path calculated, otherwise returns False."""
#     CASE_ID = CaseHandler.get_current_case()
#     path_been_calculated = sql_execute(
#         """
#         SELECT path_calculated
#          FROM Cases
#          WHERE case_id = ?;""",
#         (CASE_ID,),
#         return_value=True,
#     )
#     return bool(path_been_calculated[0][0])  # because in form e.g. [(0,)]
#
# @staticmethod
# def update_path_calculated(value: bool) -> None:
#     """Update the currently selected case to be marked as having its path calculated or not, by passing argument of
#     True or False respectively.
#     sqlite3 handles the conversion of a bool into an int to be stored in the database
#     """
#     CASE_ID = CaseHandler.get_current_case()
#     sql_execute(
#         """UPDATE Cases
#         SET path_calculated = ?
#         WHERE case_id = ?;""",
#         (value, CASE_ID),
#     )
#     print(f"case {CASE_ID} path calculated updated to {value}")
#


class OutputHandler:
    """Collection of static methods to handle the output paths for cases in the database"""

    @staticmethod
    def add_output_for_current_case(path: str) -> None:
        """Adds given output path for currently selected case to the database.

        Returns ValueError if same path is already present.
        """
        CASE_ID = CaseHandler.get_current_case()
        try:
            sql_execute(
                """INSERT INTO Output (output_path, case_id) VALUES (?, ?);""",
                (path, CASE_ID),
            )
        except sqlite3.IntegrityError:
            raise ValueError(
                f"db_helper.OutputHandler.add_output_for_current_case: same output path already exists for current case {CASE_ID}"
            )
        print(f"added output for case {CASE_ID}")

    @staticmethod
    def get_output_path_for_case(case_id: int) -> str:
        """Returns the output path stored in the database for the case with the given case_id.

        If no output path is found, returns an empty string "".
        """
        assert case_id > 0 and isinstance(
            case_id, int
        ), "db_helper.OutputHandler.get_output_path_for_case: invalid case_id"
        output_path = sql_execute(
            """
            SELECT output_path
            FROM Output
            WHERE case_id = ?;""",
            (case_id,),
            return_value=True,
        )
        if len(output_path) > 1:
            raise ValueError("multiple output paths for one case")
        if not output_path:
            return ""
        return output_path[0][0]

    @staticmethod
    def clear_output_for_current_case() -> None:
        """Delete from the database the entry for an output path for the currently selected case."""
        CASE_ID = CaseHandler.get_current_case()

        sql_execute("""DELETE FROM Output WHERE case_id = ?;""", (CASE_ID,))
        print(f"removed output for case {CASE_ID}")
