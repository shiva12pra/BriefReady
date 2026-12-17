import fs from "node:fs";
import { expect, test } from "@playwright/test";

const REQUEST_A =
  "Build a portfolio website with Home, About and Contact pages. The client will provide all images and text. Complete delivery by 30 January.";

const REQUEST_B = "Build a modern website quickly for my restaurant.";

const SCREENSHOT_DIR =
  "C:/Users/Lingaswamy/.gemini/antigravity/brain/7f5e2b1b-9226-4e7a-847f-20377ed08238/scratch";

test.describe("BriefReady Browser E2E", () => {
  test("main workflow with Request A and Request B, editing, checklist, and clipboard", async ({
    page,
    context,
  }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);

    const consoleErrors = [];
    const pageErrors = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await page.goto("/");

    // 1. Verify homepage & backend connection status
    await expect(page.getByRole("heading", { name: "BriefReady" })).toBeVisible();
    await expect(page.getByText(/Backend connected/)).toBeVisible({
      timeout: 10000,
    });

    // 2. Submit Request A
    const textarea = page.locator("#client-request-input");
    await textarea.fill(REQUEST_A);
    await page.getByRole("button", { name: "Analyse Request" }).click();

    // 3. Verify all sections A-G appear
    await expect(page.getByRole("heading", { name: "A. Original Request" })).toBeVisible({
      timeout: 10000,
    });
    await expect(page.locator("section", { hasText: "A. Original Request" })).toContainText(
      REQUEST_A
    );

    const confirmedSection = page.locator("section", {
      hasText: "B. Confirmed Requirements",
    });
    await expect(confirmedSection).toBeVisible();
    await expect(confirmedSection).toContainText(
      "Build a portfolio website with Home, About and Contact pages."
    );
    await expect(confirmedSection).toContainText("Complete delivery by 30 January.");

    await expect(
      page.locator("section", { hasText: "C. Unclear Requirements" })
    ).toBeVisible();
    await expect(
      page.locator("section", { hasText: "D. Missing Decisions" })
    ).toContainText("Acceptance criteria for project sign-off");
    await expect(
      page.locator("section", { hasText: "E. Vague Terms" })
    ).toBeVisible();

    // 4. Deliverables checklist toggle
    const deliverablesSection = page.locator("section", {
      hasText: "F. Deliverables Checklist",
    });
    await expect(deliverablesSection).toContainText("0 / 1 completed");
    const checkbox = deliverablesSection.locator('input[type="checkbox"]').first();
    await expect(checkbox).not.toBeChecked();
    await checkbox.click();
    await expect(checkbox).toBeChecked();
    await expect(deliverablesSection).toContainText("1 / 1 completed");

    // 5. Client questions & Copy All Questions clipboard verification
    const questionsSection = page.locator("section", {
      hasText: "G. Client Questions",
    });
    await expect(questionsSection).toContainText("What criteria must be met");
    await expect(questionsSection).toContainText("Why this priority:");
    await expect(questionsSection).toContainText("Impact:");
    await expect(questionsSection).toContainText("Acceptance criteria");
    await page.getByRole("button", { name: "Copy All Questions" }).click();
    await expect(
      page.getByRole("button", { name: "Copied All Questions!" })
    ).toBeVisible();
    const copiedQuestions = await page.evaluate(() =>
      navigator.clipboard.readText()
    );
    expect(copiedQuestions).toContain("What criteria must be met");

    // 6. Edit Draft Brief & verify Copy Brief copies edited content
    const overviewInput = page.locator("#brief-project-overview");
    await overviewInput.fill("Portfolio website with 3 core pages (verified edit).");
    await expect(overviewInput).toHaveValue(
      "Portfolio website with 3 core pages (verified edit)."
    );
    await expect(page.getByText("Checklist synced: 1 / 1 completed")).toBeVisible();

    await page.getByRole("button", { name: "Copy Brief" }).click();
    await expect(
      page.getByRole("button", { name: "Copied Brief!" })
    ).toBeVisible();
    const copiedBrief = await page.evaluate(() => navigator.clipboard.readText());
    expect(copiedBrief).toContain(
      "Portfolio website with 3 core pages (verified edit)."
    );
    expect(copiedBrief).toContain("## Deadline and Timeline");
    expect(copiedBrief).toContain("Complete delivery by 30 January.");

    // 6b. Download PDF & verify actual generated PDF file and content
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download PDF" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(
      /^briefready-project-brief-\d{4}-\d{2}-\d{2}\.pdf$/
    );
    const pdfPath = `${SCREENSHOT_DIR}/exported-brief-test.pdf`;
    await download.saveAs(pdfPath);
    const pdfBytes = fs.readFileSync(pdfPath);
    expect(pdfBytes.length).toBeGreaterThan(1000);
    const pdfText = pdfBytes
      .toString("latin1")
      .replace(/\\\(/g, "(")
      .replace(/\\\)/g, ")");
    expect(pdfText.startsWith("%PDF-")).toBe(true);
    expect(pdfText).toContain("Portfolio website with 3 core pages (verified edit).");
    expect(pdfText).toContain("[x] COMPLETED");
    expect(pdfText).toContain("What criteria must be met");
    expect(pdfText).toContain("Impact areas:");
    expect(pdfText).toContain("Dataset Size: 12 cases");

    // 7. Submit Request B (vague words: modern, quickly)
    await textarea.fill(REQUEST_B);
    await page.getByRole("button", { name: "Analyse Request" }).click();

    await expect(page.locator("section", { hasText: "A. Original Request" })).toContainText(
      REQUEST_B
    );
    const vagueSection = page.locator("section", { hasText: "E. Vague Terms" });
    await expect(vagueSection).toContainText("modern");
    await expect(vagueSection).toContainText("quickly");

    const unclearSection = page.locator("section", {
      hasText: "C. Unclear Requirements",
    });
    await expect(unclearSection).toContainText("modern");
    await expect(unclearSection).toContainText("quickly");

    await expect(page.locator("#brief-deadline_and_timeline")).toHaveValue(
      "To be confirmed"
    );

    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
  });

  test("error handling: empty input, in-flight duplicate guard, API error, and backend unavailable", async ({
    page,
  }) => {
    await page.goto("/");
    const submitBtn = page.getByRole("button", { name: "Analyse Request" });
    const textarea = page.locator("#client-request-input");

    // 1. Empty / short input keeps submit disabled
    await expect(submitBtn).toBeDisabled();
    await textarea.fill("   ");
    await expect(submitBtn).toBeDisabled();
    await textarea.fill("hi");
    await expect(submitBtn).toBeDisabled();
    await expect(
      page.getByText("Enter at least 5 characters to analyse.")
    ).toBeVisible();

    // 2. Loading state & duplicate submission prevention
    let analyzeCalls = 0;
    await page.route("**/api/analyze", async (route) => {
      analyzeCalls += 1;
      await new Promise((r) => setTimeout(r, 500));
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          detail: {
            error: "ai_not_configured",
            message: "GEMINI_API_KEY is not configured.",
          },
        }),
      });
    });

    await textarea.fill(REQUEST_B);
    await submitBtn.click();

    // While in flight: loading banner & disabled button
    await expect(
      page.getByRole("button", { name: "Analysing Request..." })
    ).toBeDisabled();
    await expect(
      page.getByText(/Analysing client request, verifying evidence quotes/)
    ).toBeVisible();

    // 3. API error displayed clearly
    const alert = page.getByRole("alert");
    await expect(alert).toBeVisible({ timeout: 5000 });
    await expect(alert).toContainText("GEMINI_API_KEY is not configured.");
    expect(analyzeCalls).toBe(1);

    // 4. Backend unavailable (network failure) updates alert AND ConnectionStatus
    await page.unroute("**/api/analyze");
    await page.route("**/api/analyze", (route) => route.abort("failed"));

    await page.getByRole("button", { name: "Analyse Request" }).click();
    await expect(alert).toContainText("Cannot reach the backend server.");
    await expect(page.getByText("Backend disconnected")).toBeVisible();
    await expect(page.getByRole("button", { name: "Retry" })).toBeVisible();
  });

  test("responsive layout across desktop, tablet, and mobile viewports", async ({
    page,
  }) => {
    await page.goto("/");
    await page.locator("#client-request-input").fill(REQUEST_B);
    await page.getByRole("button", { name: "Analyse Request" }).click();
    await expect(page.getByRole("heading", { name: "A. Original Request" })).toBeVisible({
      timeout: 10000,
    });

    const viewports = [
      { name: "desktop", width: 1366, height: 768 },
      { name: "tablet", width: 768, height: 1024 },
      { name: "mobile", width: 390, height: 844 },
    ];

    for (const vp of viewports) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.waitForTimeout(150);

      const overflow = await page.evaluate(() => {
        return (
          document.documentElement.scrollWidth >
          document.documentElement.clientWidth
        );
      });
      expect(overflow, `Horizontal overflow at ${vp.name}`).toBe(false);

      for (const btnName of [
        "Analyse Request",
        "Copy All Questions",
        "Copy Brief",
        "Download PDF",
      ]) {
        const btn = page.getByRole("button", { name: btnName });
        await expect(btn).toBeVisible();
        const box = await btn.boundingBox();
        expect(box, `Missing boundingBox for ${btnName} at ${vp.name}`).not.toBeNull();
        expect(box.x).toBeGreaterThanOrEqual(0);
        expect(box.x + box.width).toBeLessThanOrEqual(vp.width + 1);
      }

      await page.screenshot({
        path: `${SCREENSHOT_DIR}/briefready-${vp.name}.png`,
        fullPage: false,
      });
    }
  });

  test("benchmark evaluation summary renders measured metrics separately", async ({
    page,
  }) => {
    await page.goto("/");
    const evalSection = page.getByRole("region", {
      name: "Benchmark Evaluation Summary",
    });
    await expect(evalSection).toBeVisible();
    await expect(evalSection).toContainText("System Benchmark Evaluation");

    await page.getByRole("button", { name: "View Benchmark Metrics" }).click();
    await expect(evalSection).toContainText("Dataset Size:");
    await expect(evalSection).toContainText("12 cases");
    await expect(evalSection).toContainText("Classification (P / R / F1)");
    await expect(evalSection).toContainText("Evidence Grounding");
    await expect(evalSection).toContainText("Unsupported Retained");
    await expect(evalSection).toContainText("Missing Info Detection");
    await expect(evalSection).toContainText("How metrics are calculated:");
  });
});
