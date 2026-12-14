# Getting started with dagztagz-bills

This guide is for people who have never used a terminal. Follow it from top to bottom. Nothing here can break your computer. If a step does not work, look at [Troubleshooting](#troubleshooting) near the end.

## What this tool is

dagztagz-bills is a small program that keeps a list of your bills and deadlines in one file on your own computer. You type commands to see what is due, what is overdue, what you already paid, and how much money you need before payday. It never connects to your bank, never uses the internet, and never moves money. It is an organizing tool, not financial, legal, or tax advice. For court-ordered payments, confirm the amount, due date, and how to pay with the court clerk.

## Words you will see

- **Terminal:** a window where you type commands instead of clicking. It is also called the command line.
- **Command:** one line of text you type into the terminal. After typing it, press **Enter** (or **Return** on a Mac).
- **Python:** the programming language this tool is written in. Your computer needs it to run the tool.
- **Virtual environment:** a small private folder (named `.venv`) inside the project that holds this tool, so it does not mix with other programs on your computer.
- **Repository (repo):** the project's folder of files, as it appears on GitHub.

In the commands below, type exactly what is inside the gray boxes. Do not type the `$` if you see one in other guides. You do not need to type the prompt (the text the terminal shows before your cursor).

## Before you start: which computer do you have?

- **Mac or Linux (for example Ubuntu):** you can follow this guide as written.
- **Windows:** this tool does not work in the normal Windows terminal yet. On Windows it stops with an error, even on the first command. The workaround is **WSL** (Windows Subsystem for Linux), a free Linux system that runs inside Windows. See [Windows: set up WSL first](#windows-set-up-wsl-first) below, then follow the Linux steps.

## Step 1. Check if Python is installed

1. Open a terminal (see [How to open a terminal](#how-to-open-a-terminal) if you are not sure how).
2. Type this and press **Enter**:

```bash
python3 --version
```

3. If you see `Python 3.10` or a higher number (for example `Python 3.12.3`), you are ready. Go to Step 2.
4. If you see a lower number, or a message like `command not found` or `Python was not found`, install Python:

- **Mac:** open https://www.python.org/downloads/ in your web browser. Click the big yellow **Download Python** button. Open the downloaded file and click through the installer, keeping the default choices.
- **Linux (Ubuntu):** type `sudo apt update` and press **Enter**, then type `sudo apt install python3 python3-venv` and press **Enter**. Type your password if asked. You will not see the password as you type. That is normal.
- **Windows (inside WSL Ubuntu):** use the same two Linux commands above.

Then close the terminal, open a new one, and check again with `python3 --version`.

## Windows: set up WSL first

1. Click the **Start** button (the Windows logo, usually bottom left or bottom middle of the screen).
2. Type `PowerShell`.
3. Right-click **Windows PowerShell** (or **Terminal**) and choose **Run as administrator**. Click **Yes** if Windows asks.
4. Type this and press **Enter**:

```powershell
wsl --install
```

5. Restart your computer when it asks.
6. After the restart, Ubuntu opens and asks you to create a username and password. Pick anything you like. You will not see the password as you type.
7. From now on, open **Ubuntu** from the Start menu, and follow the Linux steps in this guide.

## How to open a terminal

- **Mac:** press **Command** and **Space** together to open Spotlight search (a search box in the middle of the screen). Type `Terminal` and press **Return**.
- **Linux (Ubuntu):** press **Ctrl**, **Alt**, and **T** together. Or click **Activities** (top left), type `Terminal`, and click the Terminal icon.
- **Windows (with WSL):** click **Start**, type `Ubuntu`, and click **Ubuntu**.

## Step 2. Download the project

Pick one way. The first way needs no extra tools.

### Way A: Download ZIP (easiest)

1. Open https://github.com/DagzTagz/dagztagz-bills in your web browser.
2. Above the list of files, on the right side, find the green **Code** button. Click it.
3. In the small menu that opens, click **Download ZIP** at the bottom.
4. Find the downloaded file, `dagztagz-bills-main.zip`. It is usually in your **Downloads** folder.
5. Unzip it:
   - **Mac:** double-click the ZIP file in Finder. A folder named `dagztagz-bills-main` appears next to it.
   - **Linux:** right-click the ZIP file in your Files app and choose **Extract Here**.
   - **Windows (WSL):** in File Explorer, right-click the ZIP file and choose **Extract All**. Then, inside Ubuntu, copy it into your Linux home folder so the tool runs faster:

     ```bash
     cp -r /mnt/c/Users/YOURNAME/Downloads/dagztagz-bills-main ~/
     ```

     Replace `YOURNAME` with your Windows user folder name.

### Way B: git clone

If you already have `git` (a tool for downloading code projects), type:

```bash
git clone https://github.com/DagzTagz/dagztagz-bills.git
```

This makes a folder named `dagztagz-bills`.

## Step 3. Go into the project folder

In the terminal, type the line for the way you downloaded, then press **Enter**:

ZIP download (Mac or Linux):

```bash
cd ~/Downloads/dagztagz-bills-main
```

ZIP download (Windows with WSL, after the copy step above):

```bash
cd ~/dagztagz-bills-main
```

git clone:

```bash
cd dagztagz-bills
```

`cd` means "change directory", which means "go into this folder". If you unzipped somewhere else, open that folder, and type `cd ` (with a space after it), then drag the folder into the terminal window and press **Enter**.

To check you are in the right place, type `ls` and press **Enter**. You should see `README.md`, `examples`, and `src` in the list.

## Step 4. Install the tool

Type these lines one at a time. Press **Enter** after each one.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

> **Important:** Do not leave off the `.` at the end of `python -m pip install -e .`. The `.` means "the project in the folder I am in right now", so run this command from the project's top folder (the one that holds `pyproject.toml`, see Step 3). If you leave the dot off, you will see this error:
>
> ```text
> -e option requires 1 argument
> ```

- The first line makes the virtual environment folder.
- The second line turns it on. Your prompt may now start with `(.venv)`.
- The third line installs the tool. It may print a few lines ending in `Successfully installed dagztagz-bills-0.2.0`.

Check that it worked:

```bash
dagztagz-bills --version
```

You should see:

```text
dagztagz-bills 0.2.0
```

**Each time you come back later**, open a terminal, go into the project folder (Step 3), and turn the virtual environment on again with `source .venv/bin/activate`. Then the `dagztagz-bills` commands work.

## Step 5. Make your first bills file by copying the example

The project comes with a made-up example file, `examples/bills.example.json`. It holds pretend bills like Rent and Electric, so you can practice safely.

First check that you do not already have a bills file, so you do not overwrite it:

```bash
ls ~/.local/share/dagztagz-bills/
```

If you see `No such file or directory`, you have no bills file yet. Continue. If you see `bills.json`, you already have one. Skip the next three lines, and use your own file from now on.

Make the folder, copy the example into it, and make the copy private:

```bash
mkdir -p ~/.local/share/dagztagz-bills
cp examples/bills.example.json ~/.local/share/dagztagz-bills/bills.json
chmod 600 ~/.local/share/dagztagz-bills/bills.json
```

- `mkdir -p` makes a folder (and does nothing if it already exists).
- `cp` copies a file.
- `chmod 600` makes the file readable only by you.
- `~` means your home folder, the folder where your personal files live.

Now you can change the pretend bills into your own. To start with an empty file instead, the other choice is `dagztagz-bills init`, which makes an empty `bills.json`, and then `dagztagz-bills add` to add bills one by one.

## Step 6. Try the most common commands

The sample output below comes from running these commands on **December 10, 2026** with the example file. Your output will be similar, but the dates and "days left" depend on the day you run it.

### See your list of bills

```bash
dagztagz-bills list
```

```text
Id                  Name                Category     Amount     Due rule         Flags
rent                Rent                housing      $1,000.00  monthly, day 1
student-loan        Student loan        loan         $150.00    monthly, day 10  autopay
car-insurance       Car insurance       insurance    $480.00    yearly, 03-20
tax-payment-plan    Tax payment plan    tax          $50.00     monthly, day 20  date?
court-payment-plan  Court payment plan  court/legal  $100.00    monthly, day 25  date?
electric            Electric            utility      $85.00     monthly, day 28

Notice: dagztagz-bills is an organizing tool. It is not financial, legal, tax, or debt-relief advice. Confirm court-ordered payments with the court clerk.
```

The **Id** is the short name you can use in other commands. `date?` means the due day is a guess that still needs checking.

### See what is due soon and what is overdue

```bash
dagztagz-bills upcoming
```

```text
As of 2026-12-10. Overdue items, then everything due in the next 30 days.

Due          Left        Bill                Category     Amount            Autopay
2026-12-01   OVERDUE 9d  Rent                housing      $1,000.00
2026-12-10   today       Student loan        loan         $150.00           autopay
2026-12-20?  10 days     Tax payment plan    tax          $50.00
2026-12-25?  15 days     Court payment plan  court/legal  $100.00
2026-12-28   18 days     Electric            utility      $45.00 of $85.00
2027-01-01   22 days     Rent                housing      $1,000.00

Total still to pay: $2,345.00 across 6 item(s).
Overdue: $1,000.00 across 1 item(s).
? = the due date is a placeholder. Confirm it with the bill or the payee.
Court-ordered payments: confirm the amount, due date, and how to pay with the court clerk. This tool cannot know what a court requires.

Notice: dagztagz-bills is an organizing tool. It is not financial, legal, tax, or debt-relief advice. Confirm court-ordered payments with the court clerk.
```

To look further ahead, add `--days`, for example `dagztagz-bills upcoming --days 45`.

### Add one of your own bills

This adds a pretend phone bill of $60.00, due on the 15th of every month:

```bash
dagztagz-bills add --name Phone --amount 60 --due monthly:15 --category utility
```

```text
Added Phone (id phone): $60.00, monthly, day 15, tracking from 2026-12-10.
```

- `--name` is the name of the bill. Put quotes around a name with spaces, like `--name "Car insurance"`.
- `--amount` is how much it costs. Do not type a `$` sign.
- `--due` is when it is due: `monthly:15` (the 15th of every month), `yearly:03-20` (every March 20), or `once:2027-01-05` (one date).
- `--category` is optional: `housing`, `loan`, `tax`, `insurance`, `court/legal`, `utility`, or `other`.

Do not put account numbers, card numbers, or Social Security numbers in a bill name or notes. The tool refuses text that looks like one, but it is best never to type them.

### Record a payment

When you have paid a bill, log it. This logs the rest of the Electric bill:

```bash
dagztagz-bills pay electric
```

```text
About to change your data file:
  Record a payment on Electric (electric)
  Amount: $45.00, paid on 2026-12-10
  Applied to the bill due 2026-12-28 ($85.00, $40.00 already paid)
  This is a pre-payment of a future due date.
Type YES to continue:
```

The tool shows what it is about to do and waits. Type `YES` in capital letters and press **Enter**. Anything else cancels, and nothing changes. You then see:

```text
Recorded $45.00 for Electric due 2026-12-28.
This tool is your own record. It does not move money or tell anyone.
```

For part of a bill, add the amount, for example `dagztagz-bills pay rent --amount 400`.

### See what you already paid

```bash
dagztagz-bills history
```

```text
Paid        Bill      Amount  For due date  Note
2026-12-03  Electric  $40.00  2026-12-28    Partial payment example
2026-12-10  Electric  $45.00  2026-12-28

Total logged: $85.00 in 2 payment(s).

Notice: dagztagz-bills is an organizing tool. It is not financial, legal, tax, or debt-relief advice. Confirm court-ordered payments with the court clerk.
```

### See how much you need before payday

Put your next payday after `--payday`, written as year-month-day:

```bash
dagztagz-bills need --payday 2026-12-31
```

```text
Cash needed from 2026-12-10 until payday 2026-12-31 (not including bills due on payday).

Due          Left        Bill                Category     Amount     Autopay
2026-12-01   OVERDUE 9d  Rent                housing      $1,000.00
2026-12-10   today       Student loan        loan         $150.00    autopay
2026-12-15   5 days      Phone               utility      $60.00
2026-12-20?  10 days     Tax payment plan    tax          $50.00
2026-12-25?  15 days     Court payment plan  court/legal  $100.00

Total needed: $1,360.00
  Autopay (leaves your account on its own): $150.00
  You pay by hand: $1,210.00
Past-due items are included, autopay ones too, until you log a payment.
? = the due date is a placeholder. Confirm it with the bill or the payee.
Court-ordered payments: confirm the amount, due date, and how to pay with the court clerk. This tool cannot know what a court requires.

Notice: dagztagz-bills is an organizing tool. It is not financial, legal, tax, or debt-relief advice. Confirm court-ordered payments with the court clerk.
```

This is what you see if you followed the steps above in order, including adding the Phone bill. The tool lists what is due before payday and the total you need.

To see every command, type `dagztagz-bills --help`. To see the options for one command, add `--help` after it, for example `dagztagz-bills add --help`. The [README](../README.md) lists every command.

## Where your data lives

Your bills are saved in one file:

```text
~/.local/share/dagztagz-bills/bills.json
```

On a Mac or Linux computer, that is inside your home folder. With WSL on Windows, it is inside your Ubuntu home folder.

- The tool never sends this file anywhere. It has no internet code at all.
- **Never upload your bills file, calendar exports (`.ics`), or spreadsheet exports (`.csv`) to GitHub** or any other public website. Do not attach them to a public issue or post.
- If you use `git` in the project folder, the project's `.gitignore` file already tells git to skip files named like `bills.json`. Still, keep your real bills outside the project folder. The default location above is outside it.
- Files you export (for reminders or spreadsheets) also hold your bill names and amounts. Keep them private too. Importing a calendar file into a cloud calendar copies that data to that service.

To see exactly where your file is and check that it is healthy:

```bash
dagztagz-bills check
```

## How to back it up

Make a copy of your bills file now and then, for example before a big change. This copies it to your home folder with today's date in the name:

```bash
cp ~/.local/share/dagztagz-bills/bills.json ~/bills-backup-$(date +%F).json
```

To get a list of your backups:

```bash
ls ~/bills-backup-*.json
```

Keep backups somewhere private, like an encrypted USB drive. Do not put them in a public place.

To restore a backup, copy it back (replace the date with the one in your backup's name):

```bash
cp ~/bills-backup-2026-12-10.json ~/.local/share/dagztagz-bills/bills.json
```

## Troubleshooting

**`dagztagz-bills: command not found`**
The virtual environment is probably not on. Go into the project folder (Step 3) and type `source .venv/bin/activate`, then try again. If that does not help, run Step 4 again.

**`python3: command not found`, or Windows says `Python was not found`**
Python is not installed, or the terminal was open before you installed it. Close the terminal, open a new one, and do Step 1 again. On some computers the command is `python` instead of `python3`. Try `python --version`.

**`ensurepip is not available` when making the virtual environment (Linux)**
The part of Python that makes virtual environments is missing. Type `sudo apt install python3-venv`, press **Enter**, then run Step 4 again.

**`No such file or directory` after `cd`**
You are not where the folder is, or the folder has a different name. Type `ls ~/Downloads` to see what is there, and use the name you see.

**`error: no data file at ... Run: dagztagz-bills init`**
There is no bills file yet. Do Step 5, or type `dagztagz-bills init` to start with an empty file.

**`Permission denied`**
The file or folder belongs to another user, or you are not allowed to change it. Do not use `sudo` with this tool. Check that you are working in your own home folder.

**A warning that the file `is readable by other users (mode 644)`**
Other users on the same computer could read your file. Fix it with the command the warning shows, for example `chmod 600 ~/.local/share/dagztagz-bills/bills.json`.

**A long error ending in `AttributeError` on Windows**
You are running the tool in the normal Windows terminal. Use Ubuntu from WSL instead (see [Windows: set up WSL first](#windows-set-up-wsl-first)).

**You typed `yes` and the change was cancelled**
The tool only accepts `YES` in capital letters. Run the command again.

## Where to get help

- Every command: `dagztagz-bills --help`
- All commands and options: [README](../README.md)
- The fields inside the data file: [data-format.md](data-format.md)
- Questions: email dagztagz369@proton.me
- Security problems: see [SECURITY.md](../SECURITY.md). Please do not post real bills or personal details in a public issue.
