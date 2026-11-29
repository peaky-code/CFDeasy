"""
Contains all data structure definitions and algorithms associated with the meshing stage.
"""

# modules from src/
import db_helper as db
import coords_helper as coords

# python standard library imports
import os

# other imports
import numpy as np
import classy_blocks as cb


class MeshablePoint(coords.Point):
    """A MeshablePoint is a (i.e. inherits from) coords_helper.Point, but stores more information to be of use when
    using classy_blocks to generate a mesh.

    These points are considered in threes, so a given set of three points refers to them as point A, B and C going in
    the order from nearest to the start point to the end point. This is the order of the input_path of the MeshableCase
    this MeshablePoint is ultimately a part of through its MeshablePath, which is the overall_path of the Case that
    the current MeshableCase inherited from (see MeshablePath and MeshableCase).

    Any given point is assumed to be the middle point, B, so one assumes there is a point before it, A, and a point
    after it, C. For more details see Documented Design.

    A key difference between MeshablePoints and Points is that any lists or tuples are now numpy arrays, to represent
    vectors and for more efficient processing in classy_blocks. This means that vector addition and subtraction can be
    used. For example if vector u is some meshable_point1's position, and if vector v is some meshable_point2's
    position, v - u is the vector uv, and if one were to normalise this (make into a unit vector), then you get the
    unit vector direction from meshable_point1 to meshable_point2 (this is used extensively throughout this meshing
    module).

    This extra information is:
      - the "sweep angle" at that point, which is the angle in radians between lines AB and BC. This is the angle that
      the elbow at a point with a non-zero sweep angle will have to "sweep" through, and if the sweep angle is 0 then
      the mesh continues as a pipe through that point
      -  the position B'_AB and B'_BC written as B_prime_AB and B_prime_BC respectively. As we are assuming any given
      point is a point B, all points have a prime_AB and a prime_BC coordinate. These positions represent where the
      centre of the start and end face of an elbow at this point would be. For more details see Documented Design.
      -  the arc radius. This is a constant of twice the pipe radius for any case, but because this information is
      required for an elbow at any given point, it is an attribute of all MeshablePoints.
    """

    def __init__(
        self,
        position: list[int],
        parent: coords.Point,
        is_start: bool,
        is_end: bool,
        arc_radius: float,
    ) -> None:
        """Position becomes a numpy array to be stored as a vector, and for more efficient processing in classy_blocks.

        parent, is_start and is_end same as coords_helper.Point
        """
        super().__init__(position, parent, is_start, is_end)
        self.position = np.array(position)  # turn into numpy array
        self.sweep_angle = None
        self.prime_AB = None
        self.prime_BC = None
        assert arc_radius > 0, "meshing.MeshablePoint.__init__: arc_radius must be > 0"
        self.arc_radius = arc_radius

    def calculate_sweep_angle(
        self, previous_point_position: np.ndarray, next_point_position: np.ndarray
    ) -> None:
        """Calculates the sweep_angle at this point and updates self.sweep_angle, the angle in radians between lines AB
        and BC.

        previous_point_position is A, self.position is B, next_point_position is C

        Uses standard vector calculation of angle between two vectors u and v using the dot product:
        u.v = |u||v|cos(theta) where theta is the angle between them and |v| denotes a vector's magnitude
        """

        # TODO testing - when angle is 0, dot product was 1.0000000000000002 due to floating point inaccuracies so np.arccos returned nan
        #  - also when dot product was 0.9999999999999998 due to floating point inaccuaries, np.arccos returned almost zero

        # vector subtraction, so considers each coordinate (i.e. compares x with x, y with y and z with z)
        AB = MeshingHelper.unit_vector(self.position - previous_point_position)
        BC = MeshingHelper.unit_vector(next_point_position - self.position)
        AB_dot_BC = np.dot(AB, BC)
        if np.isclose(AB_dot_BC, 1.0):
            AB_dot_BC = 1.0
        try:
            self.sweep_angle = np.arccos(AB_dot_BC)
            # TODO remove this old code bit, shame really it was some nice exception handling
            # try:
            #     self.sweep_angle = np.arccos(AB_dot_BC)
            # # handle error from floating point imprecision gracefully
            # except RuntimeWarning:
            #     if np.isclose(AB_dot_BC, 1.0):
            #         AB_dot_BC = 1.0
            #         self.sweep_angle = np.arccos(AB_dot_BC)
            #     else:
            #         raise RuntimeError(
            #             "meshing.MeshablePoint.calculate_sweep_angle: np.arccos returned nan"
            #         )
        except RuntimeWarning:
            raise RuntimeError(
                "meshing.MeshablePoint.calculate_sweep_angle: np.arccos returned NaN"
            )

    def calculate_prime_AB(self, previous_point_position: np.ndarray) -> None:
        """Calculate position of self.prime_AB and assign value.

        previous_point_position is A, self.position is B
        """

        # vector subtraction, so considers each coordinate (i.e. compares x with x, y with y and z with z)
        AB = MeshingHelper.unit_vector(self.position - previous_point_position)
        self.prime_AB = self.position - (
            self.arc_radius * MeshingHelper.unit_vector(AB)
        )

    def calculate_prime_BC(self, next_point_position: np.ndarray) -> None:
        """Calculate position of self.prime_BC and assign value.

        self.position is B, next_point_position is C
        """

        # vector addition and subtraction, so considers each coordinate (i.e. compares x with x, y with y and z with z)
        BC = MeshingHelper.unit_vector(next_point_position - self.position)
        self.prime_BC = self.position + (
            self.arc_radius * MeshingHelper.unit_vector(BC)
        )

    def __repr__(self) -> str:
        """For easier debugging"""
        return f"MeshablePoint {self.position}, angle:{self.sweep_angle}"


class MeshablePath(coords.Path):
    """A MeshablePath is a (i.e. inherits from) a coords_helper.Path, but is a container object of MeshablePoints,
    rather than Points.

    May be instantiated with a list of Points rather than MeshablePoints, if this is the case, call make_meshable.
    """

    def __init__(self, points: list[coords.Point] | list[MeshablePoint]) -> None:
        """self.points overwritten with list of Points (or list of MeshablePoints) used in instantiation of
        this MeshablePath
        """
        super().__init__()
        self.points = points

    def make_meshable(self, arc_radius: float) -> None:
        """Turns all Points contained by this MeshablePath into MeshablePoints.
        Updates self.points with these new MeshablePoints.

        Must give arc_radius, but this should be constant for case.
        """
        # using a path to use MeshingHelper.MakeMeshable.path

        # create empty Path to contain Points to become MeshablePoints
        path_to_be_converted = coords.Path()

        # add each point in the current self.points (which contains Points not MeshablePoints) to this Path
        for point in self.points:
            path_to_be_converted.add_point(point)

        # convert all Points to MeshablePoints in the Path
        converted_path = MeshingHelper.MakeMeshable.path(
            path_to_be_converted, arc_radius
        )

        # update self.points
        self.points = converted_path.points


class MeshableCase(coords.Case):
    """A MeshableCase is a (i.e. inherits from) a coords_helper.Case, but contains a MeshablePath of MeshablePoints
    rather than a Path of Points.

    Also has a Mesher to "mesh" this case, that is, an object containing methods to generate a mesh from the geometry
    defined by the data structures contained by MeshableCase.

    Through having a separate "Mesher", data and processing are kept separate. The MeshableCase is effectively a
    dataclass, and the Mesher performs all processing on this data, hence why the Mesher takes self as an argument.
    """

    def __init__(
        self,
        input_overall_path: MeshablePath,
        obstacles: list[coords.Obstacle],
        radius: int,
    ) -> None:
        """input_overall_path is overall_path of Path of associated Case having been turned into a MeshablePath, but
        without updating the information of each MeshablePoint (the Mesher does this) (see MeshingHelper.MakeMeshable)

        This input_overall_path becomes the input_path of this MeshableCase (see coords_helper.Case definition for
        input_path assignment)

        obstacles and radius is the same as a coords_helper.Case"""
        super().__init__(input_overall_path, obstacles, radius)
        self.mesher = Mesher(self)


# for methods using case data to encapsulate
class Mesher:
    """Processing object with methods for calculating the mesh of the geometry of its associated MeshableCase

    Call calculate_and_update_meshable_path_data() to calculate and update MeshablePoint attributes so they may be of
    use for meshing
    """

    def __init__(self, meshable_case: MeshableCase) -> None:
        """case attribute is the MeshableCase the Mesher is a mesher for"""
        self.case = meshable_case
        self.meshable_path_data_calculated = False

    # need to turn path into meshable path
    def calculate_and_update_meshable_path_data(self) -> None:
        """Calculates and updates informaion of each MeshablePoint in the MeshablePath of the associated MeshableCase.

        This includes:
          - sweep angles
          - prime AB positions
          - prime BC positions

        This must be called so the MeshableCase can be meshed.
        """

        # effectively just a pointer, not a copy (defined for ease and readability)
        points = self.case.input_path.points
        assert (
            len(points) > 0
        ), "meshing.Mesher.calculate_and_update_meshable_path_data: empty path given"

        # iterate through points, keeping track of index so we can consider previous and next points to the current one
        for index, point in enumerate(points):
            if index == 0 or index == (len(points) - 1):
                continue  # skip first and last

            # current point is B
            # calculate sweep angle between AB and BC
            point.calculate_sweep_angle(
                points[index - 1].position, points[index + 1].position
            )
            # calculate B_prime_AB for this B
            point.calculate_prime_AB(points[index - 1].position)

            # calculate B_prime_BC for this B
            point.calculate_prime_BC(points[index + 1].position)

        self.meshable_path_data_calculated = True

    def get_end_of_cylinder(self, points: list[MeshablePoint]) -> np.ndarray:
        """Given a list of MeshablePoints, find, from the starting point of that list the end of the cylinder from that
        starting point. That is, go up until the next elbow, skipping all points with a sweep angle of zero, to find
        where a cylinder from the start of the input points list should end. This should be the prime_AB of the next
        point there should be an elbow at (the first point with a non-zero sweep angle).

        A local copy of the input list of MeshablePoints is not made, so the argument is effectively a pointer so be
        aware that this method has side effects and will change the input list. This is intended behaviour as when
        meshing we want all points skipped past (to continue a cylinder through them) to be removed from the list as
        those points have been considered in the meshing.

        Assumes MeshablePoints information for MeshablePath has been set, if not, raises RuntimeWarning.
        """
        if not self.meshable_path_data_calculated:
            raise RuntimeWarning(
                "meshing.Mesher.get_end_of_cylinder: MeshablePoint data has not been calculated, call Mesher.calculate_and_update_meshable_path_data()"
            )
        init_cylinder_end_position = None

        # flag so we can start from point with same position as points[0], so until we get to this point, skip
        # all points
        reached_current_points = False

        for point in self.case.input_path.points:
            if not reached_current_points:
                if (point.position == points[0].position).all():
                    reached_current_points = True
                continue

            if point.sweep_angle == 0 or point.sweep_angle is None:
                # remove and move on to the next, i.e. continue the cylinder through this point
                # continues if not an elbow (sweep angle is 0) or if end point (sweep angle is None)
                points.remove(point)
            else:
                # at first elbow found (point with non-zero sweep angle), the end of the cylinder is the prime_AB of
                # that point
                init_cylinder_end_position = point.prime_AB
                break

        # if no elbow found, i.e. entire input points list is just one cylinder with no elbows, the end of the cylinder
        # is the end point
        if init_cylinder_end_position is None:
            init_cylinder_end_position = self.case.input_path.points[-1].position

        return init_cylinder_end_position

    def mesh(self, core_size: float, boundary_size: float) -> None:
        """Creates classy_blocks mesh from the associated MeshableCase and writes the blockMeshDict in the current
        case's folder.

        Cell density determined by core_size and boundary_size.

        For details see Documented Design.

        Assumes MeshablePoints information for MeshablePath has been set, if not, raises RuntimeWarning.
        """
        # TODO testing stuff:
        #    - show debugging shapes,
        #    - show linalg.solve matrix and coefficients method then why changed to least squares approximation
        if not self.meshable_path_data_calculated:
            raise RuntimeWarning(
                "meshing.Mesher.mesh: MeshablePoint data has not been calculated, call Mesher.calculate_and_update_meshable_path_data()"
            )

        # points we are done with will be removed from points so local scope copy being made
        points = [point for point in self.case.input_path.points]

        # all shapes will be appended to this list, then at the end of all object creation we will iterate through
        # this list and mesh them all
        shapes = []

        # first cylinder - have to consider first cylinder separately as it is not chained, it is the shape for all
        # others to be chained to and the inlet patch must be set
        init_cylinder_start_position = points[0].position
        # find init_cylinder end point, first point prime AB with non-zero sweep angle
        # this will remove from points list all points the cylinder goes straight through
        init_cylinder_end_position = self.get_end_of_cylinder(points)

        # create initial cylinder
        shapes.append(
            cb.Cylinder(
                axis_point_1=init_cylinder_start_position,
                axis_point_2=init_cylinder_end_position,
                # radius of pipe must be vector normal to axis of magnitude radius
                # (see Documented Design for more detail)
                radius_point_1=MeshingHelper.get_pipe_radius_vector(
                    start_position=init_cylinder_start_position,
                    end_position=init_cylinder_end_position,
                    radius=self.case.radius,
                ),
            )
        )

        # create cells (which classy_blocks calls "chopping")
        MeshingHelper.cb_chop(shapes[-1], core_size, boundary_size)

        # as this is the initial cylinder we set the start as the inlet patch to be used by OpenFOAM
        shapes[-1].set_start_patch("inlet")

        # all points up to, but not including the end of the initial cylinder have already been removed
        # by get_end_of_cylinder, but remove the end of the initial cylinder also to move onto the next, first elbow
        points.pop(0)

        # TODO remove debugging shapes
        debugging_shapes = []

        while points:
            # assume last shape was cylinder
            # algorithm assumes cylinder, elbow, cylinder, elbow, ... to final elbow then final cylinder considered
            # separately

            # elbow from current prime AB to current prime BC:
            current_point = points[0]

            # TODO remove debugging shapes
            current_point_indicator = cb.Face(
                [
                    [
                        current_point.position[0] - 0.05,
                        current_point.position[1] - 0.05,
                        current_point.position[2],
                    ],
                    [
                        current_point.position[0] + 0.05,
                        current_point.position[1] - 0.05,
                        current_point.position[2],
                    ],
                    [
                        current_point.position[0] + 0.05,
                        current_point.position[1] + 0.05,
                        current_point.position[2],
                    ],
                    [
                        current_point.position[0] - 0.05,
                        current_point.position[1] + 0.05,
                        current_point.position[2],
                    ],
                ]
            )
            debugging_shapes.append(cb.Extrude(current_point_indicator, 0.1))
            debugging_shapes[-1].chop(0, count=5)
            debugging_shapes[-1].chop(1, count=5)
            debugging_shapes[-1].chop(2, count=5)

            AB_direction = current_point.position - current_point.prime_AB
            AB_direction = MeshingHelper.unit_vector(AB_direction)  # normalise

            BC_direction = current_point.prime_BC - current_point.position
            BC_direction = MeshingHelper.unit_vector(BC_direction)  # normalise

            rotation_axis = np.cross(AB_direction, BC_direction)  # vector cross product
            rotation_axis = MeshingHelper.unit_vector(rotation_axis)  # normalise

            # don't need to normalise these, they will be used in solving for lambda and mu
            perp_to_AB = np.cross(rotation_axis, AB_direction)
            perp_to_BC = np.cross(rotation_axis, BC_direction)

            # TODO testing changing to least squares method as when eg xz was only singular one and was barely singular and...
            # ...lambda and mu were different and least squares gives better result for "ill conditioned matrices"
            # it is a "best-effort" solution

            # change in position from prime_BC to prime_AB, hence delta_prime
            delta_prime = current_point.prime_BC - current_point.prime_AB
            coeff_matrix = np.array(
                [
                    [perp_to_AB[0], -perp_to_BC[0]],
                    [perp_to_AB[1], -perp_to_BC[1]],
                    [perp_to_AB[2], -perp_to_BC[2]],
                ]
            )
            try:
                lambda_, mu = np.linalg.lstsq(coeff_matrix, delta_prime, rcond=None)[0]
            except np.linalg.LinAlgError as exception:
                # changing error message to a more helpful one for debugging
                raise np.linalg.LinAlgError(
                    "meshing.Mesher.mesh: solving for lambda and mu didn't converge"
                ) from exception
            # TODO tidy up
            # lambda_ = lambda_mu[0]
            # mu = lambda_mu[1]  # not used but kept for debugging for now
            # lambda should always == mu?
            variable_to_use = lambda_  # use lambda by default
            if not np.isclose(lambda_, mu):
                print("WARNING lambda != mu. lambda:", lambda_, "mu:", mu)
            if lambda_ == 0:
                variable_to_use = mu

            # TODO old method of finding exact solution
            # coefficients_xy = np.array(
            #     [
            #         [perp_to_AB[0], -perp_to_BC[0]],
            #         [perp_to_AB[1], -perp_to_BC[1]],
            #     ]
            # )
            # coefficients_yz = np.array(
            #     [
            #         [perp_to_AB[1], -perp_to_BC[1]],
            #         [perp_to_AB[2], -perp_to_BC[2]],
            #     ]
            # )
            # coefficients_xz = np.array(
            #     [
            #         [perp_to_AB[0], -perp_to_BC[0]],
            #         [perp_to_AB[2], -perp_to_BC[2]],
            #     ]
            # )
            # coefficients_matrices = [coefficients_xy, coefficients_yz, coefficients_xz]
            # ordinate_values = np.array(
            #     [
            #         current_point.prime_BC[0] - current_point.prime_AB[0],
            #         current_point.prime_BC[1] - current_point.prime_AB[1],
            #         # B_prime_BC[2] - B_prime_AB[2],
            #     ]
            # )
            # # np.linalg.solve returns coefficients [lambda, mu]
            # # TODO make nicer with a for loop and just break when it works
            # # try:
            # #     lambda_mu = np.linalg.solve(coefficients_xy, ordinate_values)
            # # except np.linalg.LinAlgError:
            # #     try:
            # #         lambda_mu = np.linalg.solve(coefficients_yz, ordinate_values)
            # #     except np.linalg.LinAlgError:
            # #         try:
            # #             lambda_mu = np.linalg.solve(coefficients_xz, ordinate_values)
            # #         except np.linalg.LinAlgError:
            # #             raise Exception("Mesher.mesh() all singular matrices")
            # for coefficient_matrix in coefficients_matrices:
            #     try:
            #         lambda_mu = np.linalg.solve(coefficient_matrix, ordinate_values)
            #         break
            #     except np.linalg.LinAlgError:
            #         continue  # try all 3 matrcies as one may be singular
            #
            # lambda_ = lambda_mu[0]
            # mu = lambda_mu[1]  # not used but kept for debugging for now
            # # lambda should always == mu?
            # variable_to_use = lambda_  # by default
            # if not np.isclose(lambda_, mu):
            #     print("warning, lambda != mu. lambda:", lambda_, "mu:", mu)
            # if lambda_ == 0:
            #     variable_to_use = mu

            # arc centre at intersection of perp_to_AB and perp_to_BC, so go lambda (or mu) along this line from
            # prime_AB
            arc_centre = current_point.prime_AB + (
                variable_to_use * MeshingHelper.unit_vector(perp_to_AB)
            )
            # TODO remove debugging shapes
            arc_centre_indicator = cb.Face(
                [
                    [
                        arc_centre[0] - 0.05,
                        arc_centre[1] - 0.05,
                        arc_centre[2],
                    ],
                    [
                        arc_centre[0] + 0.05,
                        arc_centre[1] - 0.05,
                        arc_centre[2],
                    ],
                    [
                        arc_centre[0] + 0.05,
                        arc_centre[1] + 0.05,
                        arc_centre[2],
                    ],
                    [
                        arc_centre[0] - 0.05,
                        arc_centre[1] + 0.05,
                        arc_centre[2],
                    ],
                ]
            )
            debugging_shapes.append(cb.Extrude(arc_centre_indicator, 0.5))
            debugging_shapes[-1].chop(0, count=5)
            debugging_shapes[-1].chop(1, count=5)
            debugging_shapes[-1].chop(2, count=5)

            # create elbow
            shapes.append(
                cb.Elbow.chain(
                    source=shapes[-1],  # append to last shape
                    sweep_angle=current_point.sweep_angle,
                    arc_center=arc_centre,
                    rotation_axis=rotation_axis,
                    radius_2=self.case.radius,
                )
            )
            # create cells
            MeshingHelper.cb_chop(shapes[-1], core_size, boundary_size)
            if not np.allclose(
                shapes[-1].sketch_1.center, current_point.prime_AB
            ) and not np.allclose(shapes[-1].sketch_2.center, current_point.prime_BC):
                # not fatal, but accuracy has been lost between geometry and mesh
                # from culmination of least squares approximation and floating point imprecisions
                print("WARNING elbow doesn't match up with prime AB and prime BC")

            # cylinder from current prime BC to next prime AB
            cylinder_start_position = current_point.prime_BC
            cylinder_end_position = self.get_end_of_cylinder(points)
            # np.linalg.norm returns magnitude of vector
            cylinder_length = np.linalg.norm(
                cylinder_end_position - cylinder_start_position
            )
            if cylinder_length > 0:
                shapes.append(
                    cb.Cylinder.chain(
                        source=shapes[-1],  # append to last shape
                        length=cylinder_length,
                    )
                )
                MeshingHelper.cb_chop(shapes[-1], core_size, boundary_size)

            # remove end of last cylinder, to move onto next elbow
            points.pop(0)

        # final cylinder, from penultimate prime_BC to end point
        # current_point is now the final point
        # must consider separately as need to set outlet patch
        # TESTING 19-02-2025 if already at end point then adds another cylinder on the end which we don't want
        if (shapes[-1].sketch_2.center == current_point.position).all():
            final_cylinder_start_point = current_point.prime_BC
            final_cylinder_end_point = current_point.position

            # np.linalg.norm returns magnitude of vector
            final_cylinder_length = np.linalg.norm(
                final_cylinder_end_point - final_cylinder_start_point
            )
            # create cylinder
            shapes.append(
                cb.Cylinder.chain(
                    source=shapes[-1],  # append to last shape
                    length=final_cylinder_length,
                )
            )
            # create cells
            MeshingHelper.cb_chop(shapes[-1], core_size, boundary_size)

        # set outlet patch
        shapes[-1].set_end_patch("outlet")

        # create mesh
        mesh = cb.Mesh()
        print("Number of shapes:", len(shapes))

        # debug final BC direction
        # debugging_shapes.append(
        #     cb.Cylinder(
        #         self.case.input_path.points[-10].prime_BC,
        #         self.case.input_path.points[-1].position,
        #         MeshingHelper.get_pipe_radius_vector(
        #             self.case.input_path.points[-10].prime_BC,
        #             self.case.input_path.points[-1].position,
        #             1,
        #         ),
        #     )
        # )
        # MeshingHelper.cb_chop(debugging_shapes[-1], core_size, boundary_size)

        for shape in shapes:
            mesh.add(shape)
            print("start face", shape.sketch_1.center)
            print("end face", shape.sketch_2.center)

        # TODO remove - debugging, draw all arc_centers and point B's
        # for shape in debugging_shapes:
        #     shape.set_patch("back", "debugging")
        #     shape.set_patch("front", "debugging")
        #     shape.set_patch("left", "debugging")
        #     shape.set_patch("right", "debugging")
        #     shape.set_patch("top", "debugging")
        #     shape.set_patch("bottom", "debugging")
        #     mesh.add(shape)

        # anything that wasn't an inlet or an outlet is a wall
        mesh.set_default_patch("walls", "wall")

        # write blockMeshDict
        print("writing blockMeshDict...")
        case_id = str(db.CaseHandler.get_current_case())

        # parameterised path
        case_system_path = os.path.abspath(
            os.path.join(os.getcwd(), "..", "cases", case_id, "system")
        )
        mesh.write(
            os.path.join(case_system_path, "blockMeshDict"),
            os.path.join(case_system_path, "debug.vtk"),
        )


class MeshingHelper:
    """Container of static methods that aren't part of encapsulation of case data, separating mathematical utilities
    that don't depend on the current case state. Includes methods to convert objects to their respective meshing
    subclass (in MakeMeshable)
    """

    @staticmethod
    def unit_vector(vector: np.ndarray) -> np.ndarray:
        """Return normalised form of a given vector, that is, the vector of unitary magnitude in the same direction of
        the given vector.

        Standard mathematical formula,  û = u / |u|
        """
        return vector / np.linalg.norm(vector)

    @staticmethod
    def get_pipe_radius_vector(
        start_position: np.ndarray, end_position: np.ndarray, radius: float
    ) -> np.ndarray:
        """Given the start and end positions of a cylinder (along its central axis), return a vector normal to this
        axis, pointing radially out to the edge of the cylinder along the starting face of the cylinder, acting as a
        radius vector for the cylinder.
        """
        # let A be the start of the cylider, and B be the end of the cylinder.
        pipe_axis = end_position - start_position  # vector AB
        pipe_axis = MeshingHelper.unit_vector(pipe_axis)  # normalise

        # get an arbitrary vector not parallel to pipe_axis
        # going to use [1,0,0] and if not then [0,1,0] as they can be any arbitrary vector, just as long as it's not
        # parallel to pipe_axis AB. pipe_axis was normalised so if it was parallel to (1, 0, 0) then this would
        # evaluate to True
        if (pipe_axis == np.array([1, 0, 0])).all():
            arbitrary_non_parallel = np.array([0, 1, 0])
        else:
            arbitrary_non_parallel = np.array([1, 0, 0])

        # cross product to get vector perpendicular to both axis and this arbitrary direction
        # this will point radially out in the pipe
        radius_vector = np.cross(pipe_axis, arbitrary_non_parallel)
        radius_vector = MeshingHelper.unit_vector(radius_vector)  # normalise
        radius_vector *= radius  # make of magnitude radius

        # can be anywhere along cylinder, but going along start_face for easier debugging and maintainability as can
        # find this from sketch_1 properties of cylinder
        radius_vector = start_position + radius_vector
        return radius_vector

    @staticmethod
    def cb_chop(shape: cb.construct, core_size: float, boundary_size: float) -> None:
        """Create cells of mesh in all directions of cylinder using classy_blocks chop methods.

        Less fine along axis, as flow changes are usually more significant in tangential and radial directions, so
        reducing the cell density in the axial direction reduces cell count with minimal accuracy loss.
        """
        assert (
            core_size > 0 and boundary_size > 0
        ), "meshing.MeshingHelper.cb_chop: core_size and boundary_size must be > 0"
        shape.chop_tangential(start_size=core_size)
        shape.chop_radial(start_size=core_size, end_size=boundary_size)
        shape.chop_axial(start_size=2 * core_size)

    class MakeMeshable:
        """Container of helper methods to coords_helper objects Point, Path and Case into a MeshablePoint, MeshablePath,
        or MeshableCase respectively.
        """

        @staticmethod
        def point(point: coords.Point, arc_radius: float) -> MeshablePoint:
            """Given a coords_helper.Point and arc_radius, return an equivalent MeshablePoint."""
            return MeshablePoint(
                point.position,
                point.parent,
                point.is_start,
                point.is_end,
                arc_radius,
            )

        # TODO sort out arc_radius data flow

        @staticmethod
        def path(path: coords.Path, arc_radius: float) -> MeshablePath:
            """Given a coords_helper.Path of Points and constant arc_radius for all MeshablePoints, return an equivalent
            MeshablePath of equivalent MeshablePoints."""

            meshable_points = []
            # iterate through Points, turning them into MeshablePoints
            for unmeshable_point in path.points:
                now_meshable_point = MeshingHelper.MakeMeshable.point(
                    unmeshable_point, arc_radius
                )
                meshable_points.append(now_meshable_point)

            assert len(meshable_points) == len(
                path.points
            ), "meshing.MeshingHelper.MakeMeshable.path. Lost or gained points somehow."
            return MeshablePath(meshable_points)

        @staticmethod
        def case(case: coords.Case) -> MeshableCase:
            """Given a coords_helper.Case, return an equivalent MeshableCase where the Path of Points has become a
            MeshablePath of MeshablePoints.
            """
            meshable_path = MeshingHelper.MakeMeshable.path(
                case.overall_path, case.arc_radius
            )
            meshable_path.make_meshable(case.arc_radius)
            return MeshableCase(meshable_path, case.obstacles, case.radius)
