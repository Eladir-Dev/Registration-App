"""
======================General descriptions======================
Creation Date: 9/sep/2026
File: main.py
Created by: Eduardo J. Matos
Contributers:
    *
    *
-----------------------------------------------------------------
Description:
This is the main module for the application. It contains the entry 
point for the program and initializes the necessary components.
======================Modification Info==========================
Last modification date: 9/sep/2026
Last modified by: Eduardo J. Matos
-----------------------------------------------------------------
Last modifications:
    * Somthihng
        - Description of the modification
    * 
================================================================
"""
#============Imports============#

from pathlib import Path
import runpy
import sys

#=========Code Starts===========#

if __name__ == "__main__":
    gui_src = Path(__file__).resolve().parent / "GUI" / "src"
    sys.path.insert(0, str(gui_src))
    runpy.run_path(str(gui_src / "main.py"), run_name="__main__")