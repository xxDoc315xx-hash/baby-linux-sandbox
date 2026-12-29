@echo off
title Ada RL Game Trainer (CartPole-v1)
cd /d "%~dp0"
python ada_rl_trainer.py --episodes 2000 --watch
pause
