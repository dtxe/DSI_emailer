DSI Emailer
============

CLI tool to send program emails to participants via Mailgun using Python function templates.

Required CSV columns (for current templates)
-------------------------------------------
Minimum useful columns:
* `student_email` (destination address)
* `student_name_first` (used in greeting for completion email)
* `final_standing` (drives subject text and conditional CC logic in `completion` template; also used to decide extra CC for any email)
* `assignment_1_mark` (referenced in completion template body)

You may add other columns; they are passed through the context dict. Rows missing `student_email` are skipped at send time.
