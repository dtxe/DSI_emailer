from pydantic import BaseModel


class Email(BaseModel):
    subject: str
    body: str


def completion(ctx: dict) -> Email:
    success = ctx.get('final_standing') == 'Complete'

    success_note = 'Congratulations on completing the Shell & Git module! 🎉'
    incomplete_note = 'I hope this message finds you well. I am writing to let you know that based on your assignment submissions, you did not successfully complete the Shell & Git module.'


    return Email(subject='DSI Certificates: Shell & Git Module ' + str(ctx.get('final_standing')),
                 body=f"""
Dear { ctx.get('student_name_first') },

{ success_note if success else incomplete_note }

Here is a summary of your evaluated submissions:

Assignment 1: { ctx.get('assignment_1_mark') }


{ 'The DSI Team will reach out to you with next steps.' if not success else '' }
On behalf of the teaching team, I'd like to wish you all the best in your future data science career!


Best regards,
Simeon
""")


def assignment_status(ctx: dict) -> Email:
    """Generate an assignment status reminder email.

        Context keys expected (fallback placeholders used if absent):
            - module_name: Name of the module (str)
            - assignment_name: Name of the assignment (str)
            - hard_deadline: Deadline string incl. date & time (str)
            - facilitator_name: Technical Facilitator's name (str)
        """

    subject = f"Assignment Status - Action Required for Shell & Git - Assignment"
    body = f"""
Please do not reply to this email. If you have any questions or concerns about the status of your assignment, please put them in the help channel.

Dear Participant,

We have reviewed the assignment submissions for Shell & Git and it appears that your submission for the assignment is either incomplete or missing. You have one final opportunity to submit your completed work. Please ensure your submission is received no later than [deadline]. Submissions after this deadline will not be accepted.

Not completing this assignment may result in the module being marked as incomplete, which could ultimately impact your eligibility for the certificate. It is crucial that you complete this task to maintain your standing in the certificate. For instructions on how to submit your assignment, refer to the following document:

https://github.com/UofT-DSI/onboarding/blob/main/onboarding_documents/submissions.md

Please do not reply to this email. If you have any questions or concerns about the status of your assignment, please put them in the help channel or DM your Technical Facilitator on Slack.

Best regards,
Simeon
""".strip()

    return Email(subject=subject, body=body)
