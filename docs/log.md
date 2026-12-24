# Problem log

What went wrong or changed, why, and what we did about it. Newest at the bottom.

## Step 1: data

**The first plan covered fans only.** The project is about factory machines, so it now covers all four industrial types in the dataset. The code is the same; only the list of folders grew.

**The test folder was too small for the timeline.** It has exactly 100 normal clips per machine, and the timeline needs more than that, with one clip standing for one hour. We keep back 30% of the normal training clips for it, and another 10% to set the alarm limit.

**OneDrive would have synced the dataset.** The project folder is inside OneDrive, so the recordings and the Python environment live in `C:\data` instead.

**A slow connection made the download fragile.** At under 2 MB per second the four files take most of an hour, and a dropped connection meant starting again. The script now continues from where it stopped and refuses a file whose MD5 is wrong.

**Some machines have far fewer recordings.** Slide rails 04 and 06 have 434 normal training clips each, while slide rail 00 has 968. That leaves 130 timeline clips for the two smaller ones, so the slide rail timeline can be at most 130 hours unless clips repeat. To settle in step 5.
