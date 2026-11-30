# Demo video script (target 2 minutes 30 seconds, 10 MB or less)

Record the screen with the app running (`streamlit run app/streamlit_app.py`) plus your voice. Export MP4, MOV or MKV.

| Time | On screen | Say |
|---|---|---|
| 0:00 | Slide 1 or app title | "We are PrimeQuest. CircularCredit OS helps lenders finance green upgrades for small producers, with decisions anyone can audit." |
| 0:15 | Macro Explorer, Nigeria selected | "Across 141 economies, Nigeria's account ownership matches what its infrastructure predicts. Formal borrowing does not: 9 percent against 14 expected." |
| 0:35 | Scroll to drivers and the data-quality warning | "Mobile and internet use drive access. We show data problems, such as implausible mobile-money counts, instead of hiding them." |
| 0:50 | Nigeria Individuals, gender then income breakdown | "Inside Nigeria, women are 22 points behind men. Most unbanked adults own a phone but few use the internet, so we design for USSD and agents." |
| 1:10 | Outreach scorer | "This scorer prioritises who to reach. It is never used in a credit decision." |
| 1:25 | Underwriting Lab, SYN-0030 | "This synthetic SME is declined. It spends heavily on fuel and loses inputs to waste." |
| 1:45 | Slider at full funding, comparison table | "With a financed solar and cold-storage upgrade, the engine approves part of the ask and offers a rate step-down that locks only after verification." |
| 2:05 | Decision Receipt expander | "Every case produces a receipt: rules, metrics, assumptions and their status, and no protected attributes." |
| 2:20 | Slide 11 or the limits footer | "SMEs are synthetic and assumptions are labelled. Our next step is a lender pilot. Thank you." |

## Keep it under 10 MB
Size in megabits is about 76 divided by the video length in seconds, which gives the total bitrate. For 150 seconds that is 0.5 Mbit/s, so:
```
ffmpeg -i demo.mp4 -vf "scale=1280:-2" -r 15 -c:v libx264 -b:v 380k -c:a aac -b:a 64k demo_small.mp4
```
Check the file size afterwards; if it is above 10 MB, lower `-b:v` or shorten the video.
