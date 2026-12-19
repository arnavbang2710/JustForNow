const assert = require("node:assert/strict");
const { chromium } = require("playwright-core");
async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.JFN_CHROME,
    channel: process.env.JFN_CHROME ? undefined : "chrome",
    args: process.env.JFN_SINGLE_PROCESS
      ? ["--single-process", "--disable-gpu", "--disable-software-rasterizer"]
      : [],
  });
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 810 } });
    p.setDefaultTimeout(5000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    await p.goto(process.argv[2]);
    const btn = (name) => p.getByRole("button", { name, exact: true }),
      click = async (name) => btn(name).click();
    const submit = async () => {
      await p.locator("form .primary").click();
      await p.locator("form").waitFor({ state: "hidden" });
    };
    await click("Shift summary");
    await p.locator(".digest").waitFor();
    assert.match(await p.locator(".digest").innerText(), /payments-fleet/);
    await click("Close summary");
    const critical = p
      .locator(".gauges button")
      .filter({ hasText: "Critical" });
    await critical.click();
    assert.equal(
      await p.locator("button.entry").count(),
      Number(await critical.locator("strong").innerText()),
    );
    assert.equal(await p.locator("aside h3").innerText(), "payments-fleet");
    assert.equal(await btn("Review before restoring").count(), 0);
    await critical.click();
    await click("Simulate a paused job");
    await click("Set review");
    await p.getByText("Fill from a note").click();
    await p
      .locator(".draft input")
      .fill("Until 10 AM tomorrow for the Christmas sale");
    await p.locator(".draft button").click();
    await p.getByText(/Draft ready/).waitFor();
    await submit();
    await click("Hand over");
    await p.locator("textarea[name=note]").fill("Check the export queue.");
    await submit();
    await p.locator(".brief summary").click();
    await click("Draft locally");
    assert.match(
      await p.locator(".brief pre").innerText(),
      /Check the export queue/,
    );
    await click("Skip ahead 1 day");
    await click("Review before restoring");
    await submit();
    await p.getByText("Restoration verified", { exact: true }).waitFor();
    await click("Activity");
    await p.locator("button.log").first().click();
    await p.getByText("Incident timeline").click();
    assert.ok((await p.locator(".moment").count()) >= 4);
    await p.setViewportSize({ width: 390, height: 844 });
    assert.equal(
      await p.evaluate(() => document.documentElement.scrollWidth),
      390,
    );
    assert.deepEqual(errors, []);
    console.log(
      "Passed: urgency filters, conflict, review, handover, preview, approval, timeline and mobile width.",
    );
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
