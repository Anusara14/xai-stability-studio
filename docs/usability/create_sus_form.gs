/**
 * Builds the XAI Stability Studio usability-test form (tasks + System Usability Scale) in your Google Drive.
 *
 * 1. Go to https://script.google.com and click "New project".
 * 2. Delete the sample code, paste this whole file, and click Save.
 * 3. Choose the function `createSusForm` and click Run. Allow access when Google asks (it only creates a form).
 * 4. Open "Execution log": it prints two links. Keep the EDIT link for yourself; use the FILL-IN link in the test.
 *
 * The form collects no e-mail addresses or names: participants are identified only by a code such as P01.
 * Import the answers with `uv run python report/import_form.py <downloaded.csv>` (see docs/usability/README.md).
 */

const TASKS = [
  "Find which explanation method stayed most stable in the study",
  "Upload sample_patients.csv and set diabetic = yes as the positive class",
  "Remove 20% of the values, look at the preview and add it as a scenario",
  "Choose Logistic Regression and Random Forest, one repeat, and start the run",
  "When the run has finished, download the PDF report",
]

// The ten System Usability Scale statements (Brooke, 1996), in their standard order and wording.
const SUS = [
  "I think that I would like to use this system frequently.",
  "I found the system unnecessarily complex.",
  "I thought the system was easy to use.",
  "I think that I would need the support of a technical person to be able to use this system.",
  "I found the various functions in this system were well integrated.",
  "I thought there was too much inconsistency in this system.",
  "I would imagine that most people would learn to use this system very quickly.",
  "I found the system very cumbersome to use.",
  "I felt very confident using the system.",
  "I needed to learn a lot of things before I could get going with this system.",
]

function createSusForm() {
  const form = FormApp.create("XAI Stability Studio – usability test")
  form
    .setDescription(
      "Capstone usability test (AID0404). Your answers are anonymous: we record only a code such as P01, " +
        "never your name or e-mail. Taking part is voluntary and you can stop at any time.",
    )
    .setCollectEmail(false)
    .setProgressBar(true)
    .setShowLinkToRespondAgain(true)
    .setConfirmationMessage("Thank you! Please hand the device back to the facilitator.")

  // Page 1 – filled in by the facilitator while watching
  form.addSectionHeaderItem().setTitle("For the facilitator").setHelpText("Fill this page in yourself while the participant does the tasks.")
  form
    .addTextItem()
    .setTitle("Participant code")
    .setHelpText("P01, P02, … – never a name")
    .setRequired(true)
    .setValidation(FormApp.createTextValidation().setHelpText("Use P followed by two digits, e.g. P03").requireTextMatchesPattern("^P[0-9]{2}$").build())
  form.addDateItem().setTitle("Date").setRequired(true)
  TASKS.forEach((t, i) =>
    form
      .addMultipleChoiceItem()
      .setTitle(`Task ${i + 1}: ${t}`)
      .setHelpText("Completed without help = finished without a hint within two minutes of getting stuck")
      .setChoiceValues(["Completed without help", "Not completed"])
      .setRequired(true),
  )

  // Page 2 – filled in by the participant
  form.addPageBreakItem().setTitle("Your opinion").setHelpText("Facilitator: hand the device to the participant now.\n\nFor each statement, give your first reaction.")
  SUS.forEach((s, i) => form.addScaleItem().setTitle(`${i + 1}. ${s}`).setBounds(1, 5).setLabels("Strongly disagree", "Strongly agree").setRequired(true))
  form.addParagraphTextItem().setTitle("Is there anything you would change?")

  Logger.log("EDIT link (keep for yourself): " + form.getEditUrl())
  Logger.log("FILL-IN link (use in the test): " + form.getPublishedUrl())
}
