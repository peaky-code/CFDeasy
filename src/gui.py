"""
Graphical User Interface for CFDeasy. This is the file to be executed to run the program.
Interacts with database.
Instantiates geometry and meshing objects and calls meshing operations.
Executes OpenFOAM commands.
"""

# modules from src/
import db_helper as db
import coords_helper as coords
import meshing

# python standard library imports
import os
import re
import subprocess
from shutil import copytree, rmtree
from time import time
from datetime import datetime

# other imports
import numpy as np
import pyvista
import pyvistaqt
from PyQt5 import QtWidgets, QtCore


class GUI_DB_helper:  # TODO come up with a better name
    """Container class of helper methods to interact with the database from the GUI, as often from the GUI you only have
    position of point and region of obstacle, so you must get id's for primary keys to interact with database
    """

    class RadiusHelper:
        """Contains static helper methods to interact with radius field of Cases table"""

        @staticmethod
        def update_case_radius(radius: int) -> None:
            """Given a new case radius, update the radius of the currently selected case in the database"""
            assert (
                isinstance(radius, int) and radius > 0
            ), "gui.GUI_DB_helper.RadiusHelper.update_case_radius must be positive integer. GUI should have caught this."
            case_id = db.CaseHandler.get_current_case()
            db.CaseHandler.set_case_radius(case_id, radius)

    class PointHelper:
        """Contains static helper methods to interact with Points table of database"""

        @staticmethod
        def delete_point_from_db_with_position(
            position: tuple[int, int, int] | list[int],
        ) -> None:
            """Given a position in form (x, y, z) or [x, y ,z], delete the point from the database for the currently
            selected case
            """
            point_id = db.PointHandler.get_point_id_from_position(position)
            db.PointHandler.delete_point(point_id)
            print(f"deleted point: {position} from current case")

        @staticmethod
        def edit_point_is_start_with_position(
            position: tuple[int, int, int] | list[int], is_start: bool
        ) -> None:
            """Given a position in form (x, y, z) or [x, y ,z], update the point's is_start value in the database for
            the currently selected case to the given value.
            """
            point_id = db.PointHandler.get_point_id_from_position(position)
            db.PointHandler.update_point_is_start(point_id, is_start)
            print(f"point {position} updated is_start to {is_start}")

        @staticmethod
        def edit_point_is_end_with_position(
            position: tuple[int, int, int] | list[int], is_end: bool
        ) -> None:
            """Given a position in form (x, y, z) or [x, y ,z], update the point's is_end value in the database for
            the currently selected case to the given value.
            """
            point_id = db.PointHandler.get_point_id_from_position(position)
            db.PointHandler.update_point_is_end(point_id, is_end)
            print(f"point {position} updated is_end to {is_end}")

        @staticmethod
        def edit_point_position_from_prev_position(
            new_position: tuple[int, int, int] | list[int],
            current_position: tuple[int, int, int] | list[int],
        ) -> None:
            """Given a point's position in form (x, y, z) or [x, y ,z], updates that point's coordinate in the database
            to a new given position
            """
            point_id = db.PointHandler.get_point_id_from_position(current_position)
            db.PointHandler.update_point_position(point_id, new_position)
            print(f"updated point {current_position} to new position {new_position}")

    class ObstacleHelper:
        """Contains static helper methods to interact with Obstacles table of database"""

        @staticmethod
        def add_obstacle_to_db(
            x1: int, x2: int, y1: int, y2: int, z1: int, z2: int
        ) -> None:
            """Add an obstacle to the database given its flattened region (x1, x2, y1, y2, z1, z2)"""
            db.ObstacleHandler.add_obstacle(x1, x2, y1, y2, z1, z2)
            print(f"added obstacle: [({x1}, {x2}), ({y1}, {y2}), ({z1}, {z2})]")

        @staticmethod
        def delete_obstacle_from_db(
            obstacle_region: tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
        ) -> None:
            """Delete an obstacle from the database given its obstacle_region in form ((x1, x2), (y1, y2), (z1, z2))"""
            obstacle_id = db.ObstacleHandler.get_obstacle_id_from_region(
                obstacle_region
            )
            db.ObstacleHandler.delete_obstacle(obstacle_id)
            print(f"removed obstacle {obstacle_region} with id {obstacle_id}")

        @staticmethod
        def edit_obstacle(
            new_obstacle_region: tuple[
                tuple[int, int], tuple[int, int], tuple[int, int]
            ],
            prev_obstacle_region: tuple[
                tuple[int, int], tuple[int, int], tuple[int, int]
            ],
        ) -> None:
            """Update an obstacle in the database given its current region and the region to replace it.

            Obstacle region in form ((x1, x2), (y1, y2), (z1, z2))
            """
            obstacle_id = db.ObstacleHandler.get_obstacle_id_from_region(
                prev_obstacle_region
            )
            db.ObstacleHandler.update_obstacle_region(obstacle_id, new_obstacle_region)
            print(f"updated obstacle {prev_obstacle_region} to {new_obstacle_region}")


class EditCaseDescriptionDialog(QtWidgets.QDialog):
    """Qt window to edit the description of a case."""

    def __init__(
        self, current_description: str = "", parent: QtWidgets.QMainWindow = None
    ) -> None:
        """Initialise edit case description Qt window

        Takes a current description and a parent window
        """
        # --- START OF NOT CLAIMING CREDIT FOR (exported from Qt Designer and edited with aid of AI tools) ---
        # (but commented by me)

        super().__init__(parent)
        self.setWindowTitle("Edit Case Description")
        self.layout = QtWidgets.QVBoxLayout(self)

        # text box
        self.description_edit = QtWidgets.QTextEdit(self)
        # display current description in text entry box
        self.description_edit.setText(current_description)
        self.layout.addWidget(self.description_edit)

        # confirm button
        self.confirm_button = QtWidgets.QPushButton("Confirm", self)
        self.layout.addWidget(self.confirm_button)

        # call self.accept when confirm button pressed
        self.confirm_button.clicked.connect(self.accept)
        # --- END OF NOT CLAIMING CREDIT FOR ---


    def get_description(self) -> str:
        """Returns the description that was written in the text entry box"""
        return self.description_edit.toPlainText()


class CasesWindow(QtWidgets.QMainWindow):
    """Qt window to manage your cases. The first window you see when you open the program."""

    def __init__(self) -> None:
        """Initialise case manager Qt window"""
        # --- START OF NOT CLAIMING CREDIT FOR (exported from Qt Designer and edited with aid of AI tools) ---
        # (but commented by me)

        super().__init__()
        self.setWindowTitle("Cases")
        self.setGeometry(100, 100, 1000, 500)
        self.central_widget = QtWidgets.QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QtWidgets.QVBoxLayout(self.central_widget)

        # title
        self.title_label = QtWidgets.QLabel("Cases", self)
        self.title_label.setAlignment(QtCore.Qt.AlignCenter)
        self.title_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        self.layout.addWidget(self.title_label)

        # table for cases
        self.table = QtWidgets.QTableWidget(self)
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(
            ["Case ID", "Case time of creation", "Case Description"]
        )
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 180)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.layout.addWidget(self.table)

        # buttons
        # new case button
        self.button_layout = QtWidgets.QHBoxLayout()
        self.new_case_button = QtWidgets.QPushButton("New Case", self)
        self.button_layout.addWidget(self.new_case_button)

        # delete case button
        self.delete_case_button = QtWidgets.QPushButton("Delete Selected Case", self)
        self.button_layout.addWidget(self.delete_case_button)

        # load case button
        self.load_case_button = QtWidgets.QPushButton("Load Selected Case", self)
        self.button_layout.addWidget(self.load_case_button)

        # edit case description button
        self.edit_description_button = QtWidgets.QPushButton(
            "Edit Case Description", self
        )
        self.button_layout.addWidget(self.edit_description_button)

        # open case button
        self.open_case_result_button = QtWidgets.QPushButton("Open Case Result", self)
        self.button_layout.addWidget(self.open_case_result_button)

        self.layout.addLayout(self.button_layout)

        # --- END OF NOT CLAIMING CREDIT FOR ---

        # disable open case button by default
        self.open_case_result_button.setEnabled(False)

        # linking buttons and the methods they call
        self.new_case_button.clicked.connect(self.new_case_button_press)
        self.delete_case_button.clicked.connect(self.delete_case_button_press)
        self.load_case_button.clicked.connect(self.load_case_button_press)
        self.edit_description_button.clicked.connect(
            self.edit_case_description_button_press
        )
        self.open_case_result_button.clicked.connect(self.open_case_result_button_press)

        # if selected rows change, call update_result_button
        self.table.selectionModel().selectionChanged.connect(self.update_result_button)

        # initialise database (won't do anything if already initialised)
        db.init_db()

        # load from the database on launch
        self.load_from_db()

        # delete the window when closed
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)

    def load_from_db(self) -> None:
        """Load cases stored in database and update table accordingly."""
        case_ids_and_descriptions = db.CaseHandler.get_all_cases_and_descriptions()
        for case_id, description in case_ids_and_descriptions:
            self.update_cases_table(str(case_id), description)

    def new_case_button_press(self) -> None:
        """Called when "New Case" button is pressed. Creates a new case_id, updates the Qt cases table, updates the
        database and creates the folder for the case, copying the base case's contents into it.

        To uniquely identify cases, a case's Case ID is the Unix timestamp at the time of creation.
        """

        current_timestamp = time()  # time.time(), current Unix timestamp

        # changes floating point timestamp into string to be used, removing the "." and then this as an integer
        # used in database for primary key
        # e.g. timestamp 1739113026.940752 becomes "1739113026940752" then 1739113026940752
        case_id = str(current_timestamp).replace(".", "")
        db.CaseHandler.add_case(int(case_id))
        self.update_cases_table(case_id)

        # parameterised paths
        base_case_path = os.path.abspath(os.path.join(os.getcwd(), "..", "baseCase"))
        new_case_path = os.path.abspath(
            os.path.join(os.getcwd(), "..", "cases", case_id)
        )

        # create case folder
        os.mkdir(new_case_path)
        print(f"made folder {new_case_path}")

        # shutil.copytree to copy all contents recursively
        copytree(src=base_case_path, dst=new_case_path, dirs_exist_ok=True)
        print(f"copied baseCase contents into {new_case_path}")

    def update_cases_table(self, case_id: str, description: str = "") -> None:
        """Adds a case with the given case_id and description to the Qt Cases table.

        Turns the Unix timestamp case_id into a readable date and updates the "Case time of creation" column accordingly
        """
        # Update Qt cases table
        # row_position to insert new row into is at the end, so count how many rows and the index of the new row
        # is number of rows there already are
        row_position = self.table.rowCount()
        self.table.insertRow(row_position)
        self.table.setItem(row_position, 0, QtWidgets.QTableWidgetItem(case_id))

        # first 10 digits is to the nearest second, so get these and turn into datetime object
        case_id_as_datetime = datetime.fromtimestamp(int(case_id[:10]))

        # format datetime object in weekday, month, day of the month, hour:minute:second, year
        # and cast to string
        case_id_as_datetime = str(case_id_as_datetime.strftime("%a %b %d %H:%M:%S %Y"))

        # update time of creation column
        self.table.setItem(
            row_position,
            1,
            QtWidgets.QTableWidgetItem(case_id_as_datetime),
        )

        # update description column
        self.table.setItem(row_position, 2, QtWidgets.QTableWidgetItem(description))

    def delete_case_button_press(self) -> None:
        """Delete Selected Case button has been pressed, so deletes the selected case from the Qt cases table, deletes
        from the database and deletes the case folder.

        If multiple rows selected, the top one is considered selected.
        """
        selected_rows = self.table.selectionModel().selectedRows()

        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row

            # get case_id from value of first column of selected row
            case_id = self.table.item(row, 0).text()
            # parameterised path
            case_path = os.path.abspath(
                os.path.join(os.getcwd(), "..", "cases", case_id)
            )
            rmtree(case_path)  # shutil.rmtree to delete folder and contents recursively
            print(f"deleted case {case_id} and its folder {case_path}")

            # delete from database
            db.CaseHandler.delete_case(int(case_id))

            # remove row from Qt table
            self.table.removeRow(row)

    def load_case_button_press(self) -> None:
        """Load Selected Case button has been pressed. Mark the selected case as selected in the database, and open
        the Visualisation Window

        If multiple rows selected, the top one is considered selected.
        """
        selected_rows = self.table.selectionModel().selectedRows()
        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row

            # mark case as selected in database
            db.CaseHandler.select_case(int(self.table.item(row, 0).text()))

            # make case description the title of the VisualisationWindow, and open the VisualisationWindow
            case_description = self.table.item(row, 2).text()
            self.visualisation_window = VisualisationWindow(
                case_description=case_description, parent=self
            )
            self.visualisation_window.show()

    def open_case_result_button_press(self) -> None:
        """The Open Case Result button has been pressed. Calls load_case_output, so this method is effectively a helper
        to get correct selected case_id.

        If multiple rows selected, the top one is considered selected.
        """
        selected_rows = self.table.selectionModel().selectedRows()
        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row

            # read case_id from first column of selected row
            case_id = self.table.item(row, 0).text()

            # give this case_id to load_case_output, which opens the relevant output for the case in ParaView
            self.load_case_output(int(case_id))

    def edit_case_description_button_press(self) -> None:
        """Edit Case Description button pressed. Opens a EditCaseDescriptionDialog window to get new description
        and updates the database accordingly"""
        selected_rows = self.table.selectionModel().selectedRows()
        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row

            # read description from case description column
            current_description = self.table.item(row, 2).text()

            # open an edit case description window
            dialog = EditCaseDescriptionDialog(
                current_description=current_description, parent=self
            )
            if dialog.exec() == QtWidgets.QDialog.Accepted:
                # get entered description from edit case description window
                new_description = dialog.get_description()
                # update Qt table
                self.table.setItem(row, 2, QtWidgets.QTableWidgetItem(new_description))

                # get case_id by reading from table
                case_id = int(self.table.item(row, 0).text())
                # update database
                db.CaseHandler.edit_case_description(case_id, new_description)

    def update_result_button(self) -> None:
        """Handles if the "Open Case Result" button should be greyed out or not. Called whenever selected rows
        changes.
        """
        selected_rows = self.table.selectionModel().selectedRows()
        if selected_rows:
            row = selected_rows[0].row()  # only select top selected row

            # read case_id from first column of selected row
            case_id = self.table.item(row, 0).text()

            # check if the case has an output path
            output_path = db.OutputHandler.get_output_path_for_case(int(case_id))
            if output_path:
                self.open_case_result_button.setEnabled(True)  # enable the button
            else:
                self.open_case_result_button.setEnabled(False)  # grey out the button
        else:
            # if no row was selected then keep default of greyed out
            self.open_case_result_button.setEnabled(False)

    @staticmethod
    def load_case_output(case_id: int) -> None:
        """Opens the output open.foam for the case of given case_id in ParaView.

        Static because does not depend on state of current Qt case table
        """
        assert case_id > 0, "gui.CasesWindow.load_case_output: invalid case_id"
        # get output_path from database
        output_path = db.OutputHandler.get_output_path_for_case(case_id)
        # open file in paraview
        subprocess.run(f"paraview {output_path}&", shell=True, check=True)


class EditPointDialog(QtWidgets.QDialog):
    """Qt window to edit the position of a point"""

    def __init__(
        self,
        current_point: tuple[int, int, int] = None,
        parent: QtWidgets.QMainWindow = None,
    ) -> None:
        """Initialise EditPointDialog window

        Takes a current point and a parent window
        """
        # --- START OF NOT CLAIMING CREDIT FOR (exported from Qt Designer and edited with aid of AI tools) ---
        # (but commented by me)

        super().__init__(parent)
        self.setWindowTitle("Edit Point")
        self.layout = QtWidgets.QVBoxLayout(self)

        # input fields
        self.x_input = QtWidgets.QLineEdit(self)
        self.y_input = QtWidgets.QLineEdit(self)
        self.z_input = QtWidgets.QLineEdit(self)

        # already have current position in input fields
        if current_point:
            self.x_input.setText(str(current_point[0]))
            self.y_input.setText(str(current_point[1]))
            self.z_input.setText(str(current_point[2]))

        # input fields cont.
        self.layout.addWidget(QtWidgets.QLabel("X:"))
        self.layout.addWidget(self.x_input)
        self.layout.addWidget(QtWidgets.QLabel("Y:"))
        self.layout.addWidget(self.y_input)
        self.layout.addWidget(QtWidgets.QLabel("Z:"))
        self.layout.addWidget(self.z_input)

        # confirm button
        self.confirm_button = QtWidgets.QPushButton("Confirm", self)
        self.layout.addWidget(self.confirm_button)

        # call self.accept when confirm button is clicked
        self.confirm_button.clicked.connect(self.accept)
        # --- END OF NOT CLAIMING CREDIT FOR ---

    def get_point(self) -> tuple[int, int, int] | None:
        """Returns the new point position inputted into the EditPointDialog window

        If invalid input, returns None and pops up Qt warning window
        """
        try:
            # reading from input field with .text() returns str, so cast to int
            point = (
                int(self.x_input.text()),
                int(self.y_input.text()),
                int(self.z_input.text()),
            )
            return point
        except ValueError:
            QtWidgets.QMessageBox.warning(
                self,
                "Invalid Input",
                "Please enter only integers for point coordinates.",
            )
            return


class EditObstacleDialog(QtWidgets.QDialog):
    """Qt window to edit the region of an obstacle"""

    def __init__(
        self,
        current_obstacle: tuple[
            tuple[int, int], tuple[int, int], tuple[int, int]
        ] = None,
        parent: QtWidgets.QMainWindow = None,
    ) -> None:
        """Initialise EditObstacleDialog window

        Takes a current obstacle and a parent window
        """
        # --- START OF NOT CLAIMING CREDIT FOR (exported from Qt Designer and edited with aid of AI tools) ---
        # (but commented by me)

        super().__init__(parent)
        self.setWindowTitle("Edit Obstacle")
        self.layout = QtWidgets.QVBoxLayout(self)

        # input fields
        self.x1_input = QtWidgets.QLineEdit(self)
        self.x2_input = QtWidgets.QLineEdit(self)
        self.y1_input = QtWidgets.QLineEdit(self)
        self.y2_input = QtWidgets.QLineEdit(self)
        self.z1_input = QtWidgets.QLineEdit(self)
        self.z2_input = QtWidgets.QLineEdit(self)

        # already have current region information in input fields
        if current_obstacle:
            (x1, x2), (y1, y2), (z1, z2) = current_obstacle
            self.x1_input.setText(str(x1))
            self.x2_input.setText(str(x2))
            self.y1_input.setText(str(y1))
            self.y2_input.setText(str(y2))
            self.z1_input.setText(str(z1))
            self.z2_input.setText(str(z2))

        # input fields cont.
        self.layout.addWidget(QtWidgets.QLabel("X1:"))
        self.layout.addWidget(self.x1_input)
        self.layout.addWidget(QtWidgets.QLabel("X2:"))
        self.layout.addWidget(self.x2_input)
        self.layout.addWidget(QtWidgets.QLabel("Y1:"))
        self.layout.addWidget(self.y1_input)
        self.layout.addWidget(QtWidgets.QLabel("Y2:"))
        self.layout.addWidget(self.y2_input)
        self.layout.addWidget(QtWidgets.QLabel("Z1:"))
        self.layout.addWidget(self.z1_input)
        self.layout.addWidget(QtWidgets.QLabel("Z2:"))
        self.layout.addWidget(self.z2_input)

        self.confirm_button = QtWidgets.QPushButton("Confirm", self)
        self.layout.addWidget(self.confirm_button)

        # call self.accept when confirm button is clicked
        self.confirm_button.clicked.connect(self.accept)
        # --- END OF NOT CLAIMING CREDIT FOR ---


    def get_obstacle_region(
        self,
    ) -> tuple[tuple[int, int], tuple[int, int], tuple[int, int]] | None:
        """Returns the inputted obstacle region to the EditObstacleDialog window

        If invalid input, returns None and pops up Qt warning window
        """
        try:
            # reading from input field with .text() returns str, so cast to int
            x1 = int(self.x1_input.text())
            x2 = int(self.x2_input.text())
            y1 = int(self.y1_input.text())
            y2 = int(self.y2_input.text())
            z1 = int(self.z1_input.text())
            z2 = int(self.z2_input.text())

            # ensure x1 < x2, y1 < y2, z1 < z2
            x1, x2 = sorted([x1, x2])
            y1, y2 = sorted([y1, y2])
            z1, z2 = sorted([z1, z2])

            obstacle_region = ((x1, x2), (y1, y2), (z1, z2))
            return obstacle_region
        except ValueError:
            QtWidgets.QMessageBox.warning(
                self,
                "Invalid Input",
                "Please enter only integers for obstacle coordinates.",
            )
            return


class VisualisationWindow(QtWidgets.QMainWindow):
    """Qt window to manage and visualise the geometry inputs for a case.

    Visualisation done with PyVista, embedded into the Qt window using PyVistaQt."""

    def __init__(
        self, case_description: str, parent: QtWidgets.QMainWindow = None
    ) -> None:
        """Initialise VisualisationWindow window

        Takes a case_description and a parent window
        """
        # --- START OF NOT CLAIMING CREDIT FOR (exported from Qt Designer and edited with aid of AI tools) ---
        # (but commented by me)
        super().__init__(parent)
        self.setWindowTitle(case_description)
        self.setGeometry(100, 100, 1200, 800)
        self.central_widget = QtWidgets.QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QtWidgets.QHBoxLayout(self.central_widget)

        # pyvistaqt for visual
        self.plotter = pyvistaqt.BackgroundPlotter(show=False)
        self.plotter.show_grid()
        self.plotter.camera.zoom(0.5)
        # so you can interact with pyvista window even though it is embedded
        self.layout.addWidget(self.plotter.interactor)

        # right hand side
        self.right_layout = QtWidgets.QVBoxLayout()
        self.layout.addLayout(self.right_layout)

        # radius input section
        self.radius_layout = QtWidgets.QHBoxLayout()
        self.radius_label = QtWidgets.QLabel("Radius:", self)
        self.radius_layout.addWidget(self.radius_label)

        # radius input field
        self.radius_input = QtWidgets.QLineEdit(self)
        self.radius_input.setPlaceholderText("Enter radius (integer, cm)")
        self.radius_layout.addWidget(self.radius_input)

        # radius confirm button
        self.confirm_radius_button = QtWidgets.QPushButton("Confirm Radius", self)
        self.confirm_radius_button.setEnabled(False)  # Initially greyed out
        self.radius_layout.addWidget(self.confirm_radius_button)

        self.right_layout.addLayout(self.radius_layout)

        # point section
        self.point_group = QtWidgets.QGroupBox("New Point")
        self.point_layout = QtWidgets.QVBoxLayout(self.point_group)

        # new point button
        self.new_point_button = QtWidgets.QPushButton("New Point", self)
        self.new_point_button.setEnabled(False)
        self.point_layout.addWidget(self.new_point_button)

        # point input fields
        self.point_input_layout = QtWidgets.QFormLayout()
        self.x_input = QtWidgets.QLineEdit(self)
        self.y_input = QtWidgets.QLineEdit(self)
        self.z_input = QtWidgets.QLineEdit(self)
        self.point_input_layout.addRow("X:", self.x_input)
        self.point_input_layout.addRow("Y:", self.y_input)
        self.point_input_layout.addRow("Z:", self.z_input)
        self.point_layout.addLayout(self.point_input_layout)

        self.right_layout.addWidget(self.point_group)

        # obstacle section
        self.obstacle_group = QtWidgets.QGroupBox("New Obstacle")
        self.obstacle_layout = QtWidgets.QVBoxLayout(self.obstacle_group)

        # new obstacle button
        self.new_obstacle_button = QtWidgets.QPushButton("New Obstacle", self)
        self.new_obstacle_button.setEnabled(False)
        self.obstacle_layout.addWidget(self.new_obstacle_button)

        # obstacle input fields
        self.obstacle_input_layout = QtWidgets.QFormLayout()
        self.x1_input = QtWidgets.QLineEdit(self)
        self.x2_input = QtWidgets.QLineEdit(self)
        self.y1_input = QtWidgets.QLineEdit(self)
        self.y2_input = QtWidgets.QLineEdit(self)
        self.z1_input = QtWidgets.QLineEdit(self)
        self.z2_input = QtWidgets.QLineEdit(self)
        self.obstacle_input_layout.addRow("X1:", self.x1_input)
        self.obstacle_input_layout.addRow("X2:", self.x2_input)
        self.obstacle_input_layout.addRow("Y1:", self.y1_input)
        self.obstacle_input_layout.addRow("Y2:", self.y2_input)
        self.obstacle_input_layout.addRow("Z1:", self.z1_input)
        self.obstacle_input_layout.addRow("Z2:", self.z2_input)
        self.obstacle_layout.addLayout(self.obstacle_input_layout)

        self.right_layout.addWidget(self.obstacle_group)

        # points and obstacles tables
        self.table_layout = QtWidgets.QHBoxLayout()

        # points table
        self.points_table = QtWidgets.QTableWidget(self)
        self.points_table.setColumnCount(3)
        self.points_table.setHorizontalHeaderLabels(["Point (X, Y, Z)", "Start", "End"])
        self.points_table.horizontalHeader().setStretchLastSection(True)
        self.points_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        # disable editing of table
        self.points_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table_layout.addWidget(self.points_table)

        # obstacle table
        self.obstacles_table = QtWidgets.QTableWidget(self)
        self.obstacles_table.setColumnCount(1)
        self.obstacles_table.setHorizontalHeaderLabels(
            ["Obstacles ((X1, X2), (Y1, Y2), (Z1, Z2))"]
        )
        self.obstacles_table.horizontalHeader().setStretchLastSection(True)
        self.obstacles_table.setSelectionBehavior(
            QtWidgets.QAbstractItemView.SelectRows
        )
        # disable editing of table
        self.obstacles_table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table_layout.addWidget(self.obstacles_table)

        self.right_layout.addLayout(self.table_layout)

        # points and obstacles edit and delete buttons section
        self.edit_button_layout = QtWidgets.QHBoxLayout()

        # edit point button
        self.edit_point_button = QtWidgets.QPushButton("Edit Selected Point", self)
        self.edit_button_layout.addWidget(self.edit_point_button)

        # delete point button
        self.delete_point_button = QtWidgets.QPushButton("Delete Selected Point", self)
        self.edit_button_layout.addWidget(self.delete_point_button)

        # edit obstacle button
        self.edit_obstacle_button = QtWidgets.QPushButton(
            "Edit Selected Obstacle", self
        )
        self.edit_button_layout.addWidget(self.edit_obstacle_button)

        # delete obstacle button
        self.delete_obstacle_button = QtWidgets.QPushButton(
            "Delete Selected Obstacle", self
        )
        self.edit_button_layout.addWidget(self.delete_obstacle_button)

        self.right_layout.addLayout(self.edit_button_layout)

        # calculate path and mesh buttons section
        self.path_mesh_layout = QtWidgets.QHBoxLayout()

        # calculate path button
        self.calculate_path_button = QtWidgets.QPushButton(
            "Confirm Setup and Calculate Path", self
        )
        self.path_mesh_layout.addWidget(self.calculate_path_button)

        # mesh button
        self.mesh_button = QtWidgets.QPushButton("Mesh", self)
        self.mesh_button.setEnabled(False)  # greyed out by default

        self.path_mesh_layout.addWidget(self.mesh_button)

        self.right_layout.addLayout(self.path_mesh_layout)

        # have greying out of buttons linked to input field changes
        self.radius_input.textChanged.connect(self.check_radius_input)
        self.x_input.textChanged.connect(self.check_point_inputs)
        self.y_input.textChanged.connect(self.check_point_inputs)
        self.z_input.textChanged.connect(self.check_point_inputs)
        self.x1_input.textChanged.connect(self.check_obstacle_inputs)
        self.x2_input.textChanged.connect(self.check_obstacle_inputs)
        self.y1_input.textChanged.connect(self.check_obstacle_inputs)
        self.y2_input.textChanged.connect(self.check_obstacle_inputs)
        self.z1_input.textChanged.connect(self.check_obstacle_inputs)
        self.z2_input.textChanged.connect(self.check_obstacle_inputs)

        # --- END OF NOT CLAIMING CREDIT FOR ---

        # linking buttons and the methods they call
        self.confirm_radius_button.clicked.connect(self.confirm_radius_button_press)
        self.new_point_button.clicked.connect(self.new_point_button_press)
        self.new_obstacle_button.clicked.connect(self.new_obstacle_button_press)
        self.points_table.cellChanged.connect(self.handle_checkbox_changes)
        self.edit_point_button.clicked.connect(self.edit_point_button_press)
        self.delete_point_button.clicked.connect(self.delete_point_button_press)
        self.edit_obstacle_button.clicked.connect(self.edit_obstacle_button_press)
        self.delete_obstacle_button.clicked.connect(self.delete_obstacle_button_press)
        self.calculate_path_button.clicked.connect(self.confirm_setup_button_press)
        self.mesh_button.clicked.connect(self.open_resolution_window)

        # attribute to store case object to be instantiated on path calculation and subsequently used in meshing
        self.case = None

        # keep track of if the path has been calculated
        # only set to True if path just calculated, and any change in input sets it back to False
        self.path_calculated = False

        # on opening of the VisualisationWindow read the database for that case and update GUI
        self.load_from_db()

        # delete the window when closed
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)

    def load_from_db(self) -> None:
        """Read database for the currently selected case and load into GUI the radius and any points and obstacles
        previously set for this case
        """
        # read points from db
        points = db.CaseHandler.get_current_case_points()
        for point in points:
            # add to Qt points table
            self.add_to_point_table(point, from_db=True)

        # read obstacles from db
        flattened_obstacles = db.CaseHandler.get_current_case_obstacles()
        for obstacle in flattened_obstacles:
            obstacle_region = (
                (obstacle[0], obstacle[1]),
                (obstacle[2], obstacle[3]),
                (obstacle[4], obstacle[5]),
            )
            # add to Qt obstacles table
            self.add_to_obstacle_table(obstacle_region)

        # read radius from db
        radius = db.CaseHandler.get_current_case_radius()
        if radius:
            # update radius input field
            self.radius_input.setText(str(radius))
            self.confirm_radius_button.setEnabled(False)  # grey out button

    def update_path_and_mesh_buttons(self) -> None:
        """By default, "Calculate Path" button should not be greyed out, and the "Mesh" button should. If the path is
        calculated, this should swap.
        """
        if self.path_calculated:
            # grey out calculate path button
            self.calculate_path_button.setEnabled(False)
            # stop greying out mesh button
            self.mesh_button.setEnabled(True)
        else:
            # stop greying out calculate path button
            self.calculate_path_button.setEnabled(True)
            # grey out mesh button
            self.mesh_button.setEnabled(False)

    def check_point_inputs(self) -> None:
        """Handle greying out of "New Point" button. Only stop greying out button when all input fields are filled."""
        if self.x_input.text() and self.y_input.text() and self.z_input.text():
            self.new_point_button.setEnabled(True)
        else:
            self.new_point_button.setEnabled(False)

    def check_obstacle_inputs(self) -> None:
        """Handle greying out of "New Obstacle" button. Only stop greying out button when all input fields are filled."""
        if (
            self.x1_input.text()
            and self.x2_input.text()
            and self.y1_input.text()
            and self.y2_input.text()
            and self.z1_input.text()
            and self.z2_input.text()
        ):
            self.new_obstacle_button.setEnabled(True)
        else:
            self.new_obstacle_button.setEnabled(False)

    def check_radius_input(self) -> None:
        """Handle greying out of "Confirm Radius" button. Only stop greying out button when all input fields are
        filled.
        """
        if self.radius_input.text():
            self.confirm_radius_button.setEnabled(True)
        else:
            self.confirm_radius_button.setEnabled(False)

    def confirm_radius_button_press(self) -> None:
        """Confirm Radius button was pressed. Validates input and updates database.

        If invalid input, returns None and pops up Qt warning window
        """
        try:
            # read radius from input field
            radius = int(self.radius_input.text())
            if radius <= 0:
                # so ValueError will be raised if not integer and not positive
                # therefore only positive integers accepted
                raise ValueError

            # update db
            GUI_DB_helper.RadiusHelper.update_case_radius(radius)

            self.path_calculated = False
            self.update_path_and_mesh_buttons()

            # grey out the button
            self.confirm_radius_button.setEnabled(False)
        except ValueError:
            QtWidgets.QMessageBox.warning(
                self, "Invalid Input", "Please enter a positive integer for the radius."
            )
            return

    def handle_checkbox_changes(self, row: int, column: int) -> None:
        """Whenever one of the start or end tick boxes changes, update self.path_calculated to update calculate path and
        mesh buttons, as well as update the database.

        Also updates the visualisation.
        """
        checkbox_item = self.points_table.item(row, column)
        # eval to turn "(x, y, z)" into actual tuple (x, y, z)
        position = eval(self.points_table.item(row, 0).text())
        if column == 1:  # start column
            if checkbox_item.checkState() == QtCore.Qt.Checked:
                # if start box ticked
                print(f"Start point ticked: {position}")

                # update db
                GUI_DB_helper.PointHelper.edit_point_is_start_with_position(
                    position, True
                )
                self.path_calculated = False
                self.update_path_and_mesh_buttons()

            if checkbox_item.checkState() == QtCore.Qt.Unchecked:
                # if start box unticked
                print(f"Start point unticked: {position}")

                # update db
                GUI_DB_helper.PointHelper.edit_point_is_start_with_position(
                    position, False
                )
                self.path_calculated = False
                self.update_path_and_mesh_buttons()

        elif column == 2:  # end column
            if checkbox_item.checkState() == QtCore.Qt.Checked:
                # if end box ticked
                print(f"End point ticked: {position}")

                # update db
                GUI_DB_helper.PointHelper.edit_point_is_end_with_position(
                    position, True
                )
                self.path_calculated = False
                self.update_path_and_mesh_buttons()

            if checkbox_item.checkState() == QtCore.Qt.Unchecked:
                # if end box unticked
                print(f"End point unticked: {position}")

                # update db
                GUI_DB_helper.PointHelper.edit_point_is_end_with_position(
                    position, False
                )
                self.path_calculated = False
                self.update_path_and_mesh_buttons()

        self.update_visualisation()

    def new_point_button_press(self) -> None:
        """New Point button pressed. Validates input and updates database.

        If invalid input, returns None and pops up Qt warning window
        """
        try:
            point = (
                int(self.x_input.text()),
                int(self.y_input.text()),
                int(self.z_input.text()),
            )
        except ValueError:
            QtWidgets.QMessageBox.warning(
                self,
                "Invalid Input",
                "Please enter only integers for point coordinates.",
            )
            return

        if self.point_exists(point):
            QtWidgets.QMessageBox.warning(
                self,
                "Duplicate Point",
                "A point with these coordinates already exists.",
            )
            return

        # update db
        db.PointHandler.add_point(point, False, False)

        self.path_calculated = False
        self.update_path_and_mesh_buttons()

        # update Qt points table
        self.add_to_point_table(point)

    def add_to_point_table(
        self, point: tuple[int, int, int], from_db: bool = False
    ) -> None:
        """Given a point in form (x, y, z), add it to the Qt point table. If this is being loaded from the database,
        pass arguement from_db as True so is_start and is_end values also updated the tick boxes.

        Also updates visualisation.
        """
        row = self.points_table.rowCount()

        # temporarily disconnect the cellChanged signal so as to not reset boxes
        self.points_table.cellChanged.disconnect(self.handle_checkbox_changes)
        # add the new row for the new point
        self.points_table.insertRow(row)

        # define "(x, y, z)" to be inserted into Qt points table
        point_item = QtWidgets.QTableWidgetItem(f"({point[0]}, {point[1]}, {point[2]})")
        # update table row with "(x, y, z)" in Point (X, Y, Z) column
        self.points_table.setItem(row, 0, point_item)

        # start checkbox
        start_checkbox = QtWidgets.QTableWidgetItem()
        start_checkbox.setCheckState(QtCore.Qt.Unchecked)
        self.points_table.setItem(row, 1, start_checkbox)

        # end checkbox
        end_checkbox = QtWidgets.QTableWidgetItem()
        end_checkbox.setCheckState(QtCore.Qt.Unchecked)
        self.points_table.setItem(row, 2, end_checkbox)

        if from_db:
            if point[3]:  # if is_start
                start_checkbox.setCheckState(QtCore.Qt.Checked)
            if point[4]:  # if is_end
                end_checkbox.setCheckState(QtCore.Qt.Checked)

        # reconnect the cellChanged signal
        self.points_table.cellChanged.connect(self.handle_checkbox_changes)

        # clear input fields
        self.x_input.clear()
        self.y_input.clear()
        self.z_input.clear()

        self.update_visualisation()

    def new_obstacle_button_press(self) -> None:
        """New Obstacle button pressed. Validates input and updates database.

        If invalid input, returns None and pops up Qt warning window
        """
        try:
            # reading from input field with .text() returns str, so cast to int
            x1 = int(self.x1_input.text())
            x2 = int(self.x2_input.text())
            y1 = int(self.y1_input.text())
            y2 = int(self.y2_input.text())
            z1 = int(self.z1_input.text())
            z2 = int(self.z2_input.text())
        except ValueError:
            QtWidgets.QMessageBox.warning(
                self,
                "Invalid Input",
                "Please enter only integers for obstacle coordinates.",
            )
            return

        # ensure x1 < x2, y1 < y2, z1 < z2
        x1, x2 = sorted([x1, x2])
        y1, y2 = sorted([y1, y2])
        z1, z2 = sorted([z1, z2])

        obstacle_region = ((x1, x2), (y1, y2), (z1, z2))

        # update Qt GUI
        self.path_calculated = False
        self.update_path_and_mesh_buttons()
        try:
            self.add_to_obstacle_table(obstacle_region)
        except ValueError:
            return  # do not update db if overlapping with existing obstacle

        # update db
        GUI_DB_helper.ObstacleHelper.add_obstacle_to_db(x1, x2, y1, y2, z1, z2)

    def add_to_obstacle_table(
        self, obstacle_region: tuple[tuple[int, int], tuple[int, int], tuple[int, int]]
    ) -> None:
        """Given an obstacle region, update the Qt obstacles table and update the visualisation

        If invalid input, returns None and pops up Qt warning window
        """
        if self.obstacle_overlaps_with_any(obstacle_region):
            QtWidgets.QMessageBox.warning(
                self,
                "Overlapping Obstacle",
                "This obstacle overlaps with an existing obstacle.",
            )
            raise ValueError(
                "gui.VisualisationWindow.add_to_obstacle_table: obstacle overlaps with an existing obstacle"
            )

        # add obstacle to the Qt obstacles table
        row = self.obstacles_table.rowCount()
        self.obstacles_table.insertRow(row)
        self.obstacles_table.setItem(
            row, 0, QtWidgets.QTableWidgetItem(str(obstacle_region))
        )

        # clear input fields
        self.x1_input.clear()
        self.x2_input.clear()
        self.y1_input.clear()
        self.y2_input.clear()
        self.z1_input.clear()
        self.z2_input.clear()

        self.update_visualisation()

    def edit_point_button_press(self) -> None:
        """Edit Selected Point button pressed. Validates input, updates database and updates visualisation.

        If invalid input, returns None and pops up Qt warning window
        """
        selected_rows = self.points_table.selectionModel().selectedRows()
        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row

            # eval to turn "(x, y, z)" into actual tuple (x, y, z)
            current_point = eval(self.points_table.item(row, 0).text())

            # open the edit point window
            dialog = EditPointDialog(current_point=current_point, parent=self)
            if dialog.exec() == QtWidgets.QDialog.Accepted:
                # get entered point from edit point window
                new_point = dialog.get_point()

                if self.point_exists(new_point):
                    QtWidgets.QMessageBox.warning(
                        self,
                        "Duplicate Point",
                        "A point with these coordinates already exists.",
                    )
                    return

                # update Qt GUI
                self.points_table.setItem(
                    row,
                    0,
                    QtWidgets.QTableWidgetItem(str(new_point)),
                )
                self.path_calculated = False
                self.update_path_and_mesh_buttons()

                self.update_visualisation()

                # update db
                GUI_DB_helper.PointHelper.edit_point_position_from_prev_position(
                    new_point, current_point
                )

    def edit_obstacle_button_press(self) -> None:
        """Edit Selected Obstacle button pressed. Validates input, updates database and updates visalisation.

        If invalid input, returns None and pops up Qt warning window
        """
        selected_rows = self.obstacles_table.selectionModel().selectedRows()
        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row
            # read obstacle region from Qt obstacles table
            current_obstacle_str = self.obstacles_table.item(row, 0).text()

            # eval to turn "((x1, x2), (y1, y2), (z1, z2))" into actual tuple of tuples
            current_obstacle_region = eval(current_obstacle_str)

            # open edit obstacle window
            dialog = EditObstacleDialog(
                current_obstacle=current_obstacle_region, parent=self
            )
            if dialog.exec() == QtWidgets.QDialog.Accepted:
                # get entered values from edit obstacle window
                new_obstacle_region = dialog.get_obstacle_region()
                (x1, x2), (y1, y2), (z1, z2) = new_obstacle_region

                # ensure x1 < x2, y1 < y2, z1 < z2
                x1, x2 = sorted([x1, x2])
                y1, y2 = sorted([y1, y2])
                z1, z2 = sorted([z1, z2])

                new_obstacle_region = ((x1, x2), (y1, y2), (z1, z2))

                if self.obstacle_overlaps_with_any(
                    new_obstacle_region, current_obstacle_region
                ):
                    QtWidgets.QMessageBox.warning(
                        self,
                        "Overlapping Obstacle",
                        "This obstacle overlaps with an existing obstacle.",
                    )
                    return

                # update Qt GUI
                self.obstacles_table.setItem(
                    row, 0, QtWidgets.QTableWidgetItem(str(new_obstacle_region))
                )
                self.path_calculated = False
                self.update_path_and_mesh_buttons()

                # update db
                GUI_DB_helper.ObstacleHelper.edit_obstacle(
                    new_obstacle_region, current_obstacle_region
                )

                self.update_visualisation()

    def delete_point_button_press(self) -> None:
        """Delete Selected Point button pressed. Updates database and updates visualisation."""
        selected_rows = self.points_table.selectionModel().selectedRows()
        if selected_rows:
            row = selected_rows[0].row()
            position = eval(self.points_table.item(row, 0).text())

            # db stuff me
            GUI_DB_helper.PointHelper.delete_point_from_db_with_position(position)
            self.path_calculated = False
            self.update_path_and_mesh_buttons()

            # Remove the row from the table
            self.points_table.removeRow(row)

            self.update_visualisation()

    def delete_obstacle_button_press(self) -> None:
        """Delete Selected Obstacle button pressed. Updates database and updates visualisation."""
        selected_rows = self.obstacles_table.selectionModel().selectedRows()
        if selected_rows:  # if none are selected then nothing happens
            row = selected_rows[0].row()  # only select top selected row

            # eval to turn "((x1, x2), (y1, y2), (z1, z2))" into actual tuple of tuples
            obstacle_region = eval(self.obstacles_table.item(row, 0).text())

            # update db
            GUI_DB_helper.ObstacleHelper.delete_obstacle_from_db(obstacle_region)

            # update Qt GUI
            self.path_calculated = False
            self.update_path_and_mesh_buttons()
            self.obstacles_table.removeRow(row)

            self.update_visualisation()

    def point_exists(self, point: tuple[int, int, int]) -> bool:
        """Check if a point with the same coordinates already exists in the Qt points table. Returns True if it does,
        returns False if it doesn't.
        """
        for row in range(self.points_table.rowCount()):
            existing_point = self.points_table.item(row, 0).text()
            if existing_point == str(point):
                return True
        return False

    def obstacle_overlaps_with_any(
        self,
        obstacle_region: tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
        existing_obstacle_region: (
            tuple[tuple[int, int], tuple[int, int], tuple[int, int]] | None
        ) = None,
    ) -> bool:
        """Check if an obstacle, given its region, overlaps with any existing obstacle in the Qt obstacles table,
        except from the existing obstacle being editted. If you don't want to check against an existing obstacle
        it defaults to None and won't make a difference.

        Returns True if it does, returns False if it doesn't.
        """

        def obstacles_overlap(
            obstacle_region_a: tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
            obstacle_region_b: tuple[tuple[int, int], tuple[int, int], tuple[int, int]],
        ):
            """Check if two given obstacles overlap."""
            (x1_a, x2_a), (y1_a, y2_a), (z1_a, z2_a) = obstacle_region_a
            (x1_b, x2_b), (y1_b, y2_b), (z1_b, z2_b) = obstacle_region_b

            x_overlap = x1_a <= x2_b and x2_a >= x1_b
            y_overlap = y1_a <= y2_b and y2_a >= y1_b
            z_overlap = z1_a <= z2_b and z2_a >= z1_b
            return x_overlap and y_overlap and z_overlap

        # iterate through Qt obstacles table and use obstacles_overlap to see if it overlaps with any
        for row in range(self.obstacles_table.rowCount()):
            # eval to turn "((x1, x2), (y1, y2), (z1, z2))" into actual tuple of tuples for region
            existing_obstacle = eval(self.obstacles_table.item(row, 0).text())
            if existing_obstacle == existing_obstacle_region:
                continue  # skip the obstacle being edited
            if obstacles_overlap(obstacle_region, existing_obstacle):
                return True
        return False

    def point_in_obstacle(self, point: tuple[int, int, int]) -> bool:
        """Given a point's position (x, y, z), returns True if that point is within an obstacle, returns False if not

        Assumes x1 < x2, y1 < y2, z1 < z2

        Accounts for radius, increasing obstacles in all directions by the radius
        """
        x, y, z = point
        obstacles = []
        radius = int(self.radius_input.text())  # read from gui

        # iterate through obstacles table
        for row in range(self.obstacles_table.rowCount()):
            # eval to turn "((x1, x2), (y1, y2), (z1, z2))" into actual tuple of tuples for region
            obstacles.append(eval(self.obstacles_table.item(row, 0).text()))
        for obstacle in obstacles:
            (x1, x2), (y1, y2), (z1, z2) = obstacle
            if (
                x1 - radius <= x <= x2 + radius
                and y1 - radius <= y <= y2 + radius
                and z1 - radius <= z <= z2 + radius
            ):
                return True
        return False

    def confirm_setup_button_press(self) -> None:
        """Confirm Setup and Calculate Path button pressed. Validates input and begins path finding

        The following input validations are applied:
          - Checks if a radius has been inputted
          - Checks if a point is within an obstacle
          - Checks if there is only one start and one end point, and that these are not the same point

        If any invalid input, pops up relevant Qt warning window
        """
        if not self.radius_input.text():  # i.e. if radius is ""
            QtWidgets.QMessageBox.warning(
                self, "Validation Error", "A radius must be set"
            )
            return

        # check if there are multiple start and end points, by iterating through Qt points table and counting how many
        # points have their start and end box ticked individually. If either is != 1, warning pops up.
        start_count = 0
        end_count = 0
        for row in range(self.points_table.rowCount()):
            if self.points_table.item(row, 1).checkState() == QtCore.Qt.Checked:
                start_count += 1
            if self.points_table.item(row, 2).checkState() == QtCore.Qt.Checked:
                end_count += 1

            # if there is a row where both start and end is ticked
            if (
                self.points_table.item(row, 1).checkState() == QtCore.Qt.Checked
                and self.points_table.item(row, 2).checkState() == QtCore.Qt.Checked
            ):
                QtWidgets.QMessageBox.warning(
                    self,
                    "Validation Error",
                    "One point cannot be the start and end point",
                )
                return

            # eval to turn "((x1, x2), (y1, y2), (z1, z2))" into actual tuple of tuples for region
            if self.point_in_obstacle(eval(self.points_table.item(row, 0).text())):
                QtWidgets.QMessageBox.warning(
                    self,
                    "Validation Error",
                    "There is a point within an obstacle, or the radius is such that a pipe will go through an obstacle.",
                )
                return

        if start_count != 1 or end_count != 1:
            QtWidgets.QMessageBox.warning(
                self,
                "Validation Error",
                "There must be exactly one start point and one end point.",
            )
            return

        print("Setup confirmed")
        self.calculate_path()

    def calculate_path(self) -> None:
        """Executes methods to instantiate coords_helper.Case object, calculates path and update Qt GUI accordingly."""
        # Call your function to calculate the path
        print("Calculating path...")

        self.path_calculated = True
        self.update_path_and_mesh_buttons()

        self.instantiate_case()
        self.case.calculate_path()

        print("updating visualisation to show path...")
        self.update_visualisation_to_calculated_path()

    def instantiate_case(self) -> None:
        """Instantiates coords_helper.Case object, reading information from database and stores it in self.case"""
        points = coords.Path()
        obstacles = []

        # points
        case_input_points = db.CaseHandler.get_current_case_points()
        for point in case_input_points:
            new_point = coords.Point(
                [point[0], point[1], point[2]], is_start=point[3], is_end=point[4]
            )
            points.add_point(new_point)

        # obstacles
        case_obstacles = db.CaseHandler.get_current_case_obstacles()
        for flattened_obstacle_region in case_obstacles:
            # unpack x1, x2, y1, y2, z1, z2
            obstacle = coords.Obstacle(*flattened_obstacle_region)
            obstacles.append(obstacle)

        # radius
        radius = db.CaseHandler.get_current_case_radius()

        self.case = coords.Case(points, obstacles, radius)

    def open_resolution_window(self) -> None:
        """Open the Simulation Resolution window"""
        self.resolution_window = ResolutionWindow(parent=self, case=self.case)
        self.resolution_window.show()

    def update_visualisation(self) -> None:
        """Updates and re-renders the PyVista visualisation of the inputs"""

        # clear the current visualisation
        self.plotter.clear()

        self.plotter.show_grid(color="black")

        # add obstacles as 3D "boxes" as pyvista cubes
        # read from gui, iterating through Qt obstacles table
        for row in range(self.obstacles_table.rowCount()):
            # eval to turn "((x1, x2), (y1, y2), (z1, z2))" into actual tuple of tuples for region
            obstacle = eval(self.obstacles_table.item(row, 0).text())
            (x1, x2), (y1, y2), (z1, z2) = obstacle

            box = pyvista.Cube(
                center=(
                    (x1 + x2) / 2,
                    (y1 + y2) / 2,
                    (z1 + z2) / 2,
                ),
                x_length=x2 - x1,
                y_length=y2 - y1,
                z_length=z2 - z1,
            )
            self.plotter.add_mesh(box, color="red", opacity=0.5)

        # add points
        point_positions = []
        # read from gui, iterating through Qt points table
        for row in range(self.points_table.rowCount()):
            # eval for "(x, y, z)" to (x, y, z)
            position = eval(self.points_table.item(row, 0).text())
            point_positions.append(position)

            # make start point green and end point orange
            start_checked = (
                self.points_table.item(row, 1).checkState() == QtCore.Qt.Checked
            )
            end_checked = (
                self.points_table.item(row, 2).checkState() == QtCore.Qt.Checked
            )

            if start_checked:
                self.plotter.add_mesh(
                    pyvista.Sphere(center=position, radius=0.4), color="green"
                )
            elif end_checked:
                self.plotter.add_mesh(
                    pyvista.Sphere(center=position, radius=0.4), color="orange"
                )

        if point_positions:
            # turn into numpy array so can use a pyvista glyph to plot all at once
            point_positions = np.array(
                [point for point in point_positions], dtype=np.float32
            )
            pyvista_points = pyvista.PolyData(point_positions)
            glyphs = pyvista_points.glyph(scale=False, geom=pyvista.Sphere(radius=0.25))
            self.plotter.add_mesh(glyphs, color="blue")

        self.plotter.update()

    def update_visualisation_to_calculated_path(self) -> None:
        """Updates and re-renders the PyVista visualisation of the inputs, drawing overall path produced from path
        calculation, drawing lines to connect points.

        Unlike update_visalisation() which reads from the GUI, this reads from the self.case
        """

        # clear the current visualisation
        self.plotter.clear()

        self.plotter.show_grid(color="black")

        obstacles = self.case.obstacles

        overall_path = np.array(
            [point.position for point in self.case.overall_path.points]
        )

        # add obstacles as 3D "boxes" as pyvista cubes
        for obstacle in obstacles:
            box = pyvista.Cube(
                center=(
                    (obstacle.x1 + obstacle.x2) / 2,
                    (obstacle.y1 + obstacle.y2) / 2,
                    (obstacle.z1 + obstacle.z2) / 2,
                ),
                x_length=obstacle.x2 - obstacle.x1,
                y_length=obstacle.y2 - obstacle.y1,
                z_length=obstacle.z2 - obstacle.z1,
            )
            self.plotter.add_mesh(box, color="red", opacity=0.5)

        # add points
        points = pyvista.PolyData(overall_path)
        self.plotter.add_mesh(
            points, render_points_as_spheres=True, color="blue", point_size=10
        )

        # add lines connecting points
        for i in range(len(overall_path) - 1):
            line = pyvista.Line(overall_path[i], overall_path[i + 1])
            self.plotter.add_mesh(line, color="blue", line_width=3)

        # make start point green and end point orange
        self.plotter.add_mesh(
            pyvista.Sphere(center=overall_path[0], radius=0.4),
            color="green",
            label="Start",
        )
        self.plotter.add_mesh(
            pyvista.Sphere(center=overall_path[-1], radius=0.4),
            color="orange",
            label="End",
        )

        self.plotter.render()


class ResolutionWindow(QtWidgets.QDialog):
    """Qt window for the choice between high and low resolution of both meshing and simulation"""

    def __init__(self, case: coords.Case, parent: QtWidgets.QMainWindow = None) -> None:
        """Initialise ResolutionWindow.

        Takes a coords.Case to pass to SimulationWindow.
        """
        super().__init__(parent)

        self.case = case

        self.setWindowTitle("Simulation Resolution")
        self.setGeometry(200, 200, 400, 200)

        # Qt vertical box layout
        self.layout = QtWidgets.QVBoxLayout(self)

        # check boxes
        self.low_res_checkbox = QtWidgets.QCheckBox(
            "Low resolution (recommended)", self
        )
        self.high_res_checkbox = QtWidgets.QCheckBox(
            "High resolution (may take a long time)", self
        )

        # add checkboxes to layout
        self.layout.addWidget(self.low_res_checkbox)
        self.layout.addWidget(self.high_res_checkbox)

        # confirm and mesh button
        self.confirm_mesh_button = QtWidgets.QPushButton("Confirm and Mesh", self)
        # call self.confirm mesh on press
        self.confirm_mesh_button.clicked.connect(self.confirm_mesh_button_pressed)
        # add button to layout
        self.layout.addWidget(self.confirm_mesh_button)

        # delete the window when closed
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)

    def confirm_mesh_button_pressed(self) -> None:
        """Confirm and Mesh button was pressed. Validates ResolutionWindow input to ensure only one checkbox has been
        ticked.

        Calls method to generate mesh and does error handling for it. On meshing failure, pops up a Qt warning window.

        If meshing succeeded, opens the SimulationWindow.
        """
        if self.low_res_checkbox.isChecked() and self.high_res_checkbox.isChecked():
            QtWidgets.QMessageBox.warning(self, "Warning", "Please only select one.")
            return

        if self.low_res_checkbox.isChecked():
            self.resolution = "low"
        elif self.high_res_checkbox.isChecked():
            self.resolution = "high"
        else:
            QtWidgets.QMessageBox.warning(
                self, "No Selection", "Please select a resolution."
            )
            return

        print(f"meshing with {self.resolution} resolution...")

        # grey out button and change text to "Meshing..."
        self.confirm_mesh_button.setEnabled(False)
        self.confirm_mesh_button.setText("Meshing...")
        try:
            self.mesh()
        except RuntimeError as e:
            print(e)  # for debugging
            self.confirm_mesh_button.setEnabled(True)
            self.confirm_mesh_button.setText("Confirm and Mesh")
            QtWidgets.QMessageBox.warning(
                self,
                "Meshing failed",
                "Meshing failed. OpenFOAM installation not found.",
            )
            return
        except subprocess.CalledProcessError as e:
            print(e)  # for debugging
            self.confirm_mesh_button.setEnabled(True)
            self.confirm_mesh_button.setText("Confirm and Mesh")
            QtWidgets.QMessageBox.warning(
                self,
                "Meshing failed",
                "Meshing failed. An angle was likely too sharp, try increasing bend radius and decreasing pipe radius.\nSee case-folder/system/debug.vtk",
            )
            return
        except np.linalg.LinAlgError as e:
            print(e)  # for debugging
            self.confirm_mesh_button.setEnabled(True)
            self.confirm_mesh_button.setText("Confirm and Mesh")
            QtWidgets.QMessageBox.warning(
                self,
                "Meshing failed",
                "Meshing failed. Failed to turn input geometry into mesh. Modify the input configuration and try again.",
            )
            return

        # Open the "Simulation" window
        self.simulation_window = SimulationWindow(
            resolution=self.resolution, case=self.case, parent=self
        )
        self.simulation_window.show()

    def mesh(self):
        """Generate the mesh using OpenFOAM's blockMesh and generate a VTK file of the mesh, placing this in the VTK
        folder of the case (foamToVTK does this).

        Sets core and boundary cell size, which determines cell density.

        Has side effects: Turns the self.case into a MeshableCase.
        """
        if self.resolution == "low":
            core_size = self.case.radius / 10
            boundary_size = core_size / 4
        elif self.resolution == "high":
            core_size = self.case.radius / 20
            boundary_size = core_size / 10
        else:
            raise ValueError("Resolution set incorrectly")

        # make case meshable
        self.case = meshing.MeshingHelper.MakeMeshable.case(self.case)
        self.case.mesher.calculate_and_update_meshable_path_data()

        # debugging output of geometry data
        print("MeshablePoints:")
        print("index, position, sweep_angle, prime_AB, prime_BC")
        for index, point in enumerate(self.case.input_path.points):
            print(
                index, point.position, point.sweep_angle, point.prime_AB, point.prime_BC
            )
        print("meshing...")

        # generate blockMeshDict
        self.case.mesher.mesh(core_size, boundary_size)

        # execute OpenFOAM commands ensuring correct directories
        case_id = str(db.CaseHandler.get_current_case())
        case_path = os.path.abspath(
            os.path.join(os.getcwd(), "..", "cases", case_id)
        )  # parameterised path
        run_openfoam_command(f"blockMesh -case {case_path}")
        run_openfoam_command(f"foamToVTK -noZero -noPointValues -case {case_path}")


class SimulationWindow(QtWidgets.QMainWindow):
    """Qt window to display the mesh, so that the user can confirm they want to begin the simulation.

    Mesh is displayed using an embedded PyVista window (embedded using PyVistaQt), by rendering the VTK file of the mesh
    """

    def __init__(
        self,
        resolution: str,
        case: meshing.MeshableCase,
        parent: QtWidgets.QDialog = None,
    ):
        """Initialise SimulationWindow.

        Takes the resolution, either "high" or "low", a MeshableCase and a parent window
        """
        assert resolution in [
            "high",
            "low",
        ], "gui.SimulationWindow.__init__: resolution set incorrectly"
        super().__init__(parent)
        self.setWindowTitle("Simulation")
        self.setGeometry(100, 100, 1200, 800)

        # need widget to place things on
        self.central_widget = QtWidgets.QWidget()
        self.setCentralWidget(self.central_widget)

        # horizontal layout for pyvista display on left, button on right
        self.layout = QtWidgets.QHBoxLayout(self.central_widget)

        # pyvistaqt visual
        self.plotter = pyvistaqt.BackgroundPlotter(show=False)
        self.plotter.show_grid(color="black")

        # load the VTK file and plot it on pyvista plotter
        case_id = str(db.CaseHandler.get_current_case())
        # parameterised path
        vtk_file_path = os.path.abspath(
            os.path.join(os.getcwd(), "..", "cases", case_id, "VTK", f"{case_id}_0.vtk")
        )
        mesh = pyvista.read(vtk_file_path)
        self.plotter.add_mesh(mesh, show_edges=True)

        # so you can interact with pyvista window even though it is embedded
        self.layout.addWidget(self.plotter.interactor)

        # confirm button
        self.confirm_simulation_button = QtWidgets.QPushButton(
            "Confirm mesh and run simulation", self
        )
        # call self.run_simulation on confirm button press
        self.confirm_simulation_button.clicked.connect(self.run_simulation)
        # add button to Qt layout
        self.layout.addWidget(self.confirm_simulation_button)

        self.resolution = resolution
        self.case = case

        # delete the window when closed
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)

    def run_simulation(self):
        """Run the OpenFOAM simulation, using MPI for parallel processing."""

        # grey out the confirm button and change its text to "Running simulation..."
        self.confirm_simulation_button.setEnabled(False)
        self.confirm_simulation_button.setText("Running simulation...")

        case_id = str(db.CaseHandler.get_current_case())
        # parameterised path
        case_path = os.path.abspath(os.path.join(os.getcwd(), "..", "cases", case_id))

        # get logical_processors to be used by MPI
        logical_processors = os.cpu_count()

        # make changes to openfoam setup
        self.alter_openfoam_case()

        try:
            run_openfoam_command(f"decomposePar -case {case_path}")
            run_openfoam_command(
                f"mpirun --oversubscribe -np {logical_processors} checkMesh -parallel -case {case_path}"
            )
            run_openfoam_command(
                f"mpirun --oversubscribe -np {logical_processors} foamRun -parallel -solver incompressibleFluid -case {case_path}"
            )

            # db output
            db.OutputHandler.clear_output_for_current_case()
            # parameterised path
            case_path = os.path.abspath(
                os.path.join(os.getcwd(), "..", "cases", case_id)
            )
            db.OutputHandler.add_output_for_current_case(
                os.path.join(case_path, "open.foam")
            )
        except subprocess.CalledProcessError as e:
            print(e)  # for debugging
            QtWidgets.QMessageBox.warning(
                self,
                "Simluation failed",
                "Likely a meshing error. Try a different geometry and re-mesh.",
            )
            return

        QtWidgets.QMessageBox.information(
            self,
            "Simulation Complete",
            "Simulation complete! See Cases table for output.",
        )

        self.close()

    def alter_openfoam_case(self):
        """Edits the copied base case configuration.

        Changes made:
          - 0/epsilon change mixingLength to pipe diameter
          - 0/U change inflow direction to a unit vector into the pipe
          - system/controlDict change number of iterations depending on set simulation resolution
          - system/decomposeParDict change number of subdomains to host machine's logical processors
        """
        case_id = str(db.CaseHandler.get_current_case())
        # parameterised path
        case_path = os.path.abspath(os.path.join(os.getcwd(), "..", "cases", case_id))

        # epsilon (rate of dissipation of turbulent kinetic energy)
        # read
        with open(os.path.join(case_path, "0", "epsilon"), "r") as file:
            epsilon = file.read()

        pipe_diameter = 2 * self.case.radius / 100  # in m
        # replacing d in "diameter d;" with pipe_diameter
        # group 1, g<1>, matches "diameter" followed by 0 or more whitespace characters, \s*
        # between groups matches one or more alphanumeric characters, \w+
        # group 2, g<2>, matches ";"
        # replaces string between groups
        updated_epsilon = re.sub(
            r"(diameter\s*)\w+(;)", rf"\g<1>{pipe_diameter}\g<2>", epsilon
        )

        # write
        with open(os.path.join(case_path, "0", "epsilon"), "w") as file:
            file.write(updated_epsilon)

        # inlet velocity (U)
        with open(os.path.join(case_path, "0", "U"), "r") as file:
            U = file.read()

        # using this as it's a unit vector in initial direction
        initial_AB = (
            self.case.input_path.points[1].position
            - self.case.input_path.points[0].position
        )
        inlet_velocity = meshing.MeshingHelper.unit_vector(initial_AB)

        # from [x, y, z] to "x y z"
        inlet_velocity_to_str = " ".join(map(str, inlet_velocity))

        # replacing u in "inletU uniform (u);" with inlet_velocity "x y z"
        # group 1, g<1>, matches "inletU" followed by 1 or more whitespace characters, \s+, followed by "uniform",
        # followed again by \s+, followed by "("
        # between groups matches one or more alphanumeric characters, \w+
        # group 2, g<2>, matches ");"
        # replaces string between groups with inlet_velocity_to_str
        updated_U = re.sub(
            r"(inletU\s+uniform\s+\()\w+(\);)", rf"\g<1>{inlet_velocity_to_str}\g<2>", U
        )

        # write
        with open(os.path.join(case_path, "0", "U"), "w") as file:
            file.write(updated_U)

        # decomposeParDict
        logical_processors = os.cpu_count()
        with open(os.path.join(case_path, "system", "decomposeParDict"), "r") as file:
            decomposeParDict = file.read()

        # number of subdomains
        # replaces n in "numberOfSubdomains n;" with number of logical processors
        # group 1, g<1>, matches "numberOfSubdomains" followed by 1 or more whitespace characters, \s+
        # between groups matches one or more alphanumeric characters, \w+
        # group 2, g<2>, matches ";"
        # replaces string between groups with logical_processors
        updated_decomposeParDict = re.sub(
            r"(numberOfSubdomains\s+)\w+(;)",
            rf"\g<1>{logical_processors}\g<2>",
            decomposeParDict,
        )

        # hierarchical coefficients
        # if logical processors can be divided by three, split all 3 vector directions evenly between processors
        # if not, half and half for x and y and 1 for z. better than not being parallel.
        if logical_processors == 1 or logical_processors % 2 != 0:
            # 1 or odd logical processors, parallel processing can't be utilised
            coeffs = [1, 1, 1]
        else:
            # eg [2, 2, 1] for 4 logical processors
            # eg [3, 2, 1] for 6 logical processors
            # eg [4, 2, 1] for 8 logical processors
            # etc
            coeffs = [logical_processors // 2, 2, 1]

        coeffs = " ".join(map(str, coeffs))  # turn e.g. [2, 2, 1] to "2 2 1"

        # replaces coeffs in "n (coeffs);" with above coeffs variable
        # group 1, g<1>, matches "n" followed by 1 or more whitespace characters, \s+, followed by "("
        # between groups matches one or more alphanumeric characters, \w+
        # TODO check changing .+ in "n (coeffs);" to \w+ worked
        # group 2, g<2>, matches ");"
        # replaces string between groups with coeffs
        updated_decomposeParDict = re.sub(
            r"(n\s+\()\w+(\);)", rf"\g<1>{coeffs}\g<2>", updated_decomposeParDict
        )

        # write
        with open(os.path.join(case_path, "system", "decomposeParDict"), "w") as file:
            file.write(updated_decomposeParDict)

        # number of iterations
        # low resolution, low number of iterations (30)
        # high resolution, high number of iterations (100)
        if self.resolution == "low":
            iterations = 30
        elif self.resolution == "high":
            iterations = 100
        else:
            raise ValueError("Resolution set incorrectly")

        # read
        with open(os.path.join(case_path, "system", "controlDict"), "r") as file:
            controlDict = file.read()

        # replacing 30 in "endTime 30;" number of iterations
        # group 1, g<1>, matches "endTime" followed by 1 or more whitespace characters, \s+
        # between groups matches one or more digits, \d+
        # group 2, g<2>, matches ";"
        # replaces string between groups with iterations
        updated_controlDict = re.sub(
            r"(endTime\s+)\d+(;)", rf"\g<1>{iterations}\g<2>", controlDict
        )

        # write
        with open(os.path.join(case_path, "system", "controlDict"), "w") as file:
            file.write(updated_controlDict)


def run_openfoam_command(command: str):
    """Executes a given OpenFOAM command, finding the installation path and ensuring the command will be found by
    subprocess.run

    If OpenFOAM installation not found, raises RuntimeError.
    Other failures raise subprocess.CalledProcessError.
    """
    if not os.path.exists("/opt/openfoam12/"):
        raise RuntimeError("OpenFOAM12 installation not found.")
    command_to_run = f"source /opt/openfoam12/etc/bashrc && {command}"
    subprocess.run(
        f"bash -c '{command_to_run}'",
        check=True,
        shell=True,
    )


if __name__ == "__main__":
    # standard PyQt execution, see https://github.com/pyqt/examples/tree/_/src/01%20PyQt%20QLabel
    # Accessed 09/02/2025
    app = QtWidgets.QApplication([])
    window = CasesWindow()
    window.show()
    app.exec()
