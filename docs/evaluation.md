# Measuring how well the app sees

Target: 30 cups, 10 of them kept aside as test cups.

1. Put each cup's photos in its own folder: `eval/photos/c01/above.jpg`, `eval/photos/c01/left.jpg`, ...
2. `kafemanteia eval prepare` checks the photos and stores the versions you will label (one cheap API call per cup).
3. `kafemanteia eval split` draws the 10 test cups at random and locks them. Fewer than 30 cups? Add `--few`.
4. `kafemanteia eval label` opens the labelling page. Label **every** cup, test cups too, and press "This cup is finished".
   Write in the note what the shape looks like, not what it means.
5. `kafemanteia eval run` lets the app read the 20 development cups and prints the report.
   Labels freeze at that point, so nobody can adjust them to the answer.
6. `kafemanteia eval learn eval/results/<run>` turns your corrections into hints (`data/learned.json`): symbols that were
   confused become lookalikes, and your notes become examples. Then repeat step 5 and compare.
7. At the very end, once: `kafemanteia eval run --set test`. The errors on test cups are never listed.

**Reading the numbers**

- *Precision*: of the shapes the app reported, how many you labelled too. *Recall*: of the shapes you labelled, how many the app found.
- *Place only* ignores the name. *First choice* needs the right name. *Any of 3* accepts any of the three candidates.
- Ten cups give a rough signal. Always look at the counts and the range next to each percentage.
- Two people often see different things in the same stain. Your labels are one careful opinion, not the truth.
