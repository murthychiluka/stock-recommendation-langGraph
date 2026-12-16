@REM  @echo off
@REM  echo Starting Stock Recommendation Backend Server...
@REM  REM cd backend
@REM  uvicorn backend.main:app --reload --port 8000
@REM  pause
@echo off
echo Starting Stock Recommendation Backend Server...

python -m uvicorn main:app --reload

pause