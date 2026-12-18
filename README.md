# Architecture-Project
Repository for my 2026 Architecture class project

This project will involve using an Oz64 dev board along with a camera to run an AI model that I will train from my laptop first (since the board itself does not have a lot of space for training and will run very slow) to recognize specific objects. I'll also be adding a button that's hooked up to a GPIO pin to trigger the detection. For this project, I'll be using twenty sided dice from my D&D dice collection, since they come in a variety of shapes and colors that would help train the model to do better at detecting them. The model is trained to detect various other kinds of dice to help with distinction between types of dice since it otherwise detects all dice as d20s.

## Timeline
10-16-2026 (Check in #2 (week 2?)): I have the parts I'll need to complete this assignment, as well as the AI model downloaded and ready to begin training.

10-27-26 (check in #3 (week 3)): I was under the impression last week that the model was ready to train, but I stood corrected. I needed to install a couple of extra packages in a virtual environment. This week I also gathered a dataset to train with (both image files and reference files to give the dimensions in the photos where the dice were).

11-4-2026 (Check in #4 (week 4)): This week's submission is the files created during last week's training session. I was preoccupied with exams and did not make much progress.

Check in #5 (11-23-26): Haven't had the most amount of time to complete the project over the last few weeks, but have put several hours over the course of the last few days trying to finish up proper model training. The model is now in a state of working 95% of the time with proper lighting. Camera now detects dice and usually does not recognize other objects as dice. Most recent data set trained the model with roughly 8600 images. (See link in dataset_link.md for most recent dataset.)

Check in #6 (12-1-26): This week I spent most of the time spent on this project trying to get the board to cooperate with the laptop. I plan on debugging this issue in the coming week so I can wrap up the project.

Check in #7 (12-8-26): Project now has working python code with an active host location to show camera feed via browser. Currently having an issue with the board not detecting camera input. Camera is connected to board through USB.

Check in #8 (12-17-26): Settings on the board had to be changed in order to view the camera. Once camera was visible, code had to be altered to increase detection speed (it was running very slow). Button was hooked up and debugged to get it working.
