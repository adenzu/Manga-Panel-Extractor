@echo off
rem Builds the Windows executable into dist\MangaPanelExtractor
rem Run from anywhere; uses the python on PATH (activate your virtual environment first)
python "%~dp0build.py" %*
