For this project you will make a program that accesses the database using  
natural language using a local llm. It is worth 10 pts.

This project uses the database from project 2\. If yours does not work at  
all, you can get a working one from another group, and make sure to cite  
them in your README. If yours mostly works, you can just use it as long as  
it has many tables and all the data. If it has both these features it will  
work fine for this project.

This program will have several parts. Much of the programming work will be  
debugging, you are encouraged to use online LLMs for debugging and  
figuring out the project. However, **all chat logs must be uploaded.**

If you are unsure of any part of this project, you should as an LLM to  
explain it to you. AI use is permitted for this project. The good ones  
right now are the latest models from Claude, gemini neon/hydrogen etc, and open AI  
chatgpt.  
You should have free access to Gemini through your rutgers email address and  
the others through various free trials. YOU MUST INCLUDE ALL TRANSCRIPTS OF  
ALL CHATS.

IF agentic programming is used, you can have the agent reconstruct synthetic chat logs

For all parts: You may need to install new packages using pip or pip3.

ON ILAB:  
1\. A stub python program which takes in as an argument a SELECT SQL  
query, and prints out the results on the database. (Note pandas may be  
helpful for table formatting). You can also make this program  
work by reading from stdin when no argument is passed, you will need  
to adjust the ssh tunnel to pass via stdin as well. This last sentence is  
optional, it is find to pass arguments as well

LOCALLY:  
1\. Make a prompt file which is a subset of the previous SQL script including only  
the create table statements and a few insert ones. This file should include all prompt instructions. 

2\. Get an llm running. You must use one that uses up to 4 billion  
parameters to keep the project fair for everyone. I recommend  
Phi-4 Mini 3.8B or Qwen 3.5 Coder both of which are available on hugginface. You will need to  
install packages to make it work, I recommend llamma\_cpp\_python, but any one is fine.

3\. Do very basic text processing to make a prompt it will include  
instructions (e.g. write and SQL query) the entire file that you  
wrote, and the user's question.  
\- Instructions may be along the lines of "Write an SQL query in  
response to the following schema and question" But you will need to  
experiment to see what works best.  
\- The better your prompt the less text processing you will need to  
do, be sure to ask the other llms what good prompts might be.

4\. Write code to make a second propt that includes the results of the query, the query itself and the users question. The prompt should tell the llm to answer the question using the results.

5\. Write logic to have a loop where you take questions from the user and  
feed them into the llm. The loop should end and close the program if  
the user types in the exact string "exit"

6\. Process the response to extract only the SQL query. (iteratively adjust  
your text processing and your prompt to find something that works)

6\. Use an SSH tunnel to call the script you wrote on ilab with the output  
of the llm. (I recommend paramiko) YOU MUST NOT TAKE IN PASSWORDS IN A  
VISIBLE WAY. You should prompt the user using getpass library.

7\. Put all of this together to make an interactive program that displays  
the results of the query to the user, along with an LLM descritption.  
\|SSH credentials (username, then password)\|-\>\[SSH TUNNEL\]  
\|User question\| \+ \[scema from project 1\] \+ \[prompt language\]-\>\[LLM\]-  
\>\[Some Text\]-\>\[5. String processer\]-\>\|SQL SELECT QUERY FROM INSIDE THAT  
TEXT\|  
\|SQL SELECT QUERY FROM INSIDE THAT TEXT\|-\>\[SSH TUNNEL\]-\>\[stub python  
program on ILAB\]-\>\[Postgres.cs.rutgers.edu postgres instance\]-\>\|Table\|  
\|Table\| \-\> \[SSH TUNNEL\] \-\> LLM \-\> \|Print out answer\|  
EXTRA CREDIT  
\------------  
This part is only recommended if you find yourself with spare time, it  
will take more time than it is worth in points.  
This part is worth up to 3 points (3% of your final grade) in extra  
credit.  
If you are unsure of any part of this project, you should as an LLM to explain it to you. AI use is permitted for this project. The good ones  
right now are Claude gemini and chat GPT. You should have free access to  
gemeni through your rutgers email address and the others through varios  
free trials. YOU MUST INCLUDE ALL TRANSCRIPTS OF ALL CHATS.  
The goal of this project is to have a working front end for your project.  
In order to make this work you will need to choose a frontend framework,  
you may choose any one you like.  
The points will be awarded as follows:  
1 pt: basic working frontend that provides the functionality that the  
backend did. For this you need a textbox to enter in the natural language  
query and be able to see the output. you should also be able to go back  
and make new question once you are done looking at the output. You will also need an outbox that shows the LLM summary of the results

1 pt organized interactive tables that you can sort and interact with. The  
output table should be well formatted and have interactive tables. You  
should also in general have an attractive interface that looks modern. This should be in addition to the functionality in the previous part.

1pt Debugging view. There should be a toggleable debugging view. This should allow the user to see the query, the result from the database, along with the question and answer. This should have separate boxes in the output  
screen to show the SQL query, and the table and another box to show the  
output of the LLM, along with the original query done by the user.

Academic Dishonesty  
\------------------  
Code copied from anywhere will be dealt with according to the Rutgers  
Academic Dishonesty policy.  
If the copied code's source is referenced, the maximum penalty will be 75%  
off the given assingment,  
and likely nothing depending on how much was copied and whether you had  
the license.  
It is OK to take code from official language documentation, but you should  
still cite it.  
If the code is not cited, and makes up a substantial portion of the  
project, the MINIMUM penalty will be  
a zero on the assignment.

RUBRIC:  
We will test on 5 queries, it must work for 3 of them. I will make sure  
all 5 work on my machine.  
3 pts: Your ilab program works correctly, taking in a SELECT query as the  
first argument and printing a well formatted table that can be read.  
3 pts: You have a running LLM that can take in instructions and return  
some text(steps 2-3)  
2 pts: You have working non-llm logic that takes the llm response and  
turns it into a single SELECT query string(Step 1,5) And you have a query  
file including the necessary create table scripts (IF YOU DIDN"T DO THE  
PREVIOUS STEP, YOU CAN SHOW THAT THIS WORKS BY MANUALLY FEEDING IN AN LLM  
RESPONSE FROM ONLINE MODELS) and feeds this back into the original llm  
2 pts: You got the SSH tunnel working and assembled all previos steps into  
a coherent program that accomplishes the task. (Step 4,6-7)  
ADDITIONAL DEMERIT:  
\- 3 points no readme.  
\- 5 points Do not include full LLM transcripts.  
\-? other missing parts not covered by previos sections.  
\-2 points we cannot get your program to work, but video shows it works on your machine

TO TURN IN:  
1\. The working scripts called database\_llm.py to run locally and  
ilab\_script.py to run on ilab machine.  
1a. The SQL scripts to create the database.  
2\. The prompt file that gives the prompt to the llm  
2a. If not completely generated by the code, the text of the second prompt  
3\. A video of your project working (or a link to an uploaded one). It  
should show success on at least 3 different queries. All 3 should be  
successful.  
4\. A readme:  
Naming all team members  
their contributions  
What you found challenging  
What you found interesting  
Did you do the extra credit?  
How do I run your code? (include installing of all required packages)  
4\. transcripts of all chats you used to complete this project.  
HINTS:  
A good testing query is "How many mortgages have a loan value greater than  
the applicant income?"  
And "What is the average income of owner occupied applications?" and "What  
is the most common loan denial reason?"  
My context window is 2048 larger context will let you pass more of your  
schema at the expense of slower llm.  
if you end your prompt with the sql flag it will be a lot more likely to  
immediately give an SQL query.  
