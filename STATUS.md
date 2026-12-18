(Status report 8 from final check in)
The camera now works properly after some alterations to the permissions on 
the board. The code had to be altered in order to detect the dice at a 
quicker speed (typically detects and places boxes on screen in about 8 
seconds. The feed isn't the clearest, but it is the best I could get it to 
before the deadline. I spent a fair bit of time trying to get the physical 
button to work, but it now turns the camera on and off.

(Status report 7 from check in #7)
The project now has working python code that directs the camera feed to a 
browser running locally to show what the AI is detecting. However, the board 
has been having issues detecting the camera. These issues will need to be 
debugged and fixed by the final deadline. I know the camera works, as it 
acts just fine as a video source when running the model on the laptop 
instead of the board, so more research into the issue is required.

(Status report 6 from check in #6)
This week resulted in a fair bit of struggle in terms of getting the board 
to reconnect with my laptop. I wanted to spend more time on it, but spent 
a lot of time with family over Thanksgiving break. In the coming week I 
intend to spend more time on it, as well as move the AI to the board, hook 
up my camera to it, and hopefully hook up a button for activation. It is 
also worth mentioning that last week I had to add other dice to the project 
to give the AI something to compare against so it could determine the 
difference between dice types.

(Status report 5 from check in 5)
Haven't had the most amount of time to complete the project over the last 
few weeks, but have put several hours over the last few days trying to 
finish up proper model training. The model now works 95% of the time with 
good lighting. Camera now detects dice.

(status report 4 from check in 4)
I did not accomplish much this week. I was preoccupied with studying 
for two exams and homework assignments for other classes. This week's 
commit includes the files created from the training test last week. I 
plan to do more this week in terms of training and actual code work 
since I don't have to worry about other classes as much.

(Status report 3 from third check in)
This week, I took pictures for a dataset (about 72 images) and ran them 
through a website called roboflow to gather the proper dimensions for 
each image where the yolov8-nano model should be detecting the dice. I 
ran into a few issues when attempting to begin training. I had to install 
a handful of packages such as the roboflow pip package and an ultralytics 
package so I could run yolo on my machine. I began training the model and 
had it run through the 72 images (see attached folders called "test", 
"train", and "valid". I also had to install a few packages and run a 
python3 virtual environment in order to properly download the roboflow 
package. This has been a learning experience and I now know more of what 
to expect from future experiences such as this one.

(Status report 2 from second check in)
The last two weeks have not been as productive as planned. All of the parts 
for the project have arrived and I am in a place where I can start working 
with them. The AI model has been selected and downloaded, and I will begin 
training with it soon. I apologize more was not done by this check in. I 
had a late start, as well as having a lot of other assignments that 
unfortunately have taken priority lately. I will have more to show by the 
next check in.


(Status report 1 from first check in)
This week, I got the parts for the project ordered and am waiting for them to 
come in. I did some research on AI models to figure out which would be the 
most optimal for training, but have yet to select one for the project. I don't 
currently have any code since I don't have a dev board to test it with yet.
