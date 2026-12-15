import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ executablePath: process.env.CHROME });
try {
  for (const width of [1280, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    page.setDefaultTimeout(
      process.env.LAB_URL?.startsWith("https:") ? 65000 : 6000,
    );
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    await page.goto(process.env.LAB_URL || "http://127.0.0.1:18762/");
    const click = (t) =>
      page.getByRole("button", { name: t, exact: true }).click();
    const visible = (t) => page.getByText(t, { exact: true }).first().waitFor();
    await visible("Matches all five worlds");
    await page.locator(".plot svg").waitFor();
    const author = page
      .locator("footer")
      .getByRole("link", { name: "Eray Acikgoz", exact: true });
    await author.waitFor();
    assert.equal(
      await author.getAttribute("href"),
      "https://huggingface.co/erayack",
    );
    assert.equal(
      await page.locator("footer").innerText(),
      "Independent evaluation by Eray Acikgoz",
    );
    await page.screenshot({ path: `../../logs/lab-${width}.png` });
    await click("PromQL Playground");
    await page.locator("textarea").fill("sum(");
    await click("Run query");
    await visible("Does not match");
    await click("Query Doctor");
    await click("Show answer");
    await click("Apply reference");
    await click("Run query");
    await visible("Matches all five worlds");
    await click("Incident Room");
    await visible("Incident investigation");
    const diagnosis = page.getByLabel("Diagnosis");
    await diagnosis.selectOption("unknown");
    const check = page.getByRole("button", { name: "Check", exact: true });
    assert(await check.isDisabled());
    for (let i = 0; i < 6 && (await check.isDisabled()); i++)
      await click("Reveal next signal");
    await check.click();
    await page.getByText(/Withheld signal:|Confirmed by:/).waitFor();
    await page.getByRole("button", { name: "Next case" }).click();
    await visible("Incident investigation");
    assert.equal(await diagnosis.inputValue(), "");
    await click("Audit dashboard panels");
    await page.locator("img").waitFor();
    assert(await page.locator("img").evaluate((el) => el.naturalWidth > 0));
    await click("Model Arena");
    await page.locator("article").first().waitFor();
    const flash = page.getByRole("button", { name: /^Flash only/ });
    if (process.env.REQUIRE_FLASH || (await flash.count())) {
      await flash.waitFor();
      const cases = page.locator('select[aria-label="Recorded case"] option');
      assert.equal(await cases.count(), 30);
      assert.equal(await page.locator(".reports article").count(), 3);
      await flash.click();
      assert.equal(await page.locator(".reports article").count(), 1);
      if (process.env.REQUIRE_FLASH) assert.equal(await cases.count(), 300);
      const last = (await cases.allTextContents()).at(-1);
      await page.getByLabel("Recorded case").selectOption(last);
      await page.getByText("Scores by category").click();
      assert.equal(await page.locator(".reports tbody tr").count(), 10);
      await click("Shared cases (30)");
      assert.equal(await cases.count(), 30);
    }
    if (process.env.REQUIRE_AUDIT) {
      await click("Incidents");
      const pairs = page.getByLabel("Compare evidence");
      assert.equal(await pairs.locator("option").count(), 100);
      await visible("Confirmation withheld");
      const marks = page.locator(".audit mark");
      assert.equal(await marks.count(), 2);
      const lines = await marks.allTextContents();
      assert.notEqual(lines[0], lines[1]);
      const initial = await page.locator(".audit ol").first().innerText();
      await pairs.selectOption("99");
      await page.waitForFunction((before) => {
        const list = document.querySelector(".audit ol");
        return list && list.innerText !== before;
      }, initial);
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await click("Dashboard JSON");
      const panels = page.getByLabel("Inspect panel");
      assert.equal(await panels.locator("option").count(), 50);
      await panels.selectOption("49");
      await visible("d-49 · panel audit");
      await page.locator(".audit pre").filter({ hasText: '"expr"' }).waitFor();
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await click("PromQL v2 · MCP");
      const filter = page.getByLabel("Comparison", { exact: true });
      await filter.selectOption("2");
      const feedbackCases = page.getByLabel("Feedback case").locator("option");
      assert.equal(await feedbackCases.count(), 5);
      await filter.selectOption("3");
      assert.equal(await feedbackCases.count(), 500);
      await page.getByLabel("Feedback case").selectOption("499");
      await page.getByText("Execution result shown to Flash").click();
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
      await click("PromQL v1");
      assert.equal(
        await page.locator('select[aria-label="Recorded case"] option').count(),
        30,
      );
    }
    await click("Hardware Explorer");
    await page.locator("tbody").first().waitFor();
    if (process.env.REQUIRE_FLASH) {
      await page.getByText(/16,384-token attempt/).waitFor();
      assert.equal(await page.locator(".reports tbody tr").count(), 42);
    }
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(errors, []);
    await page.close();
    console.log("passed", width);
  }
} finally {
  await browser.close();
}
