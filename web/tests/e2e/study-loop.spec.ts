import { expect, test } from "@playwright/test";
import path from "node:path";

// The spec's two end-to-end paths: ask -> click a citation, and a quiz from
// question to final score. Uses a small generated PDF so it runs anywhere.
const PDF = path.join(import.meta.dirname, "fixtures", "sorting.pdf");

test("upload, ask with a citation, then take a quiz", async ({ page }) => {
  await page.goto("/");
  const name = `E2E course ${Date.now()}`;
  await page.getByLabel("Course name").fill(name);
  await page.getByRole("button", { name: "Create course" }).click();
  await expect(page.getByRole("heading", { name })).toBeVisible();

  await page.getByLabel("Upload a PDF or PPTX file").setInputFiles(PDF);
  await expect(page.getByText("Ready", { exact: true })).toBeVisible({ timeout: 60_000 });

  // Ask: the answer carries a chip that opens the cited slide.
  await page.getByRole("link", { name: "Ask" }).click();
  await page.getByLabel("Your question").fill("What is the worst case of quicksort?");
  await page.keyboard.press("Enter");
  const chip = page.getByRole("link", { name: /^p\. \d+/ }).first();
  await expect(chip).toBeVisible({ timeout: 30_000 });
  await chip.click();
  await expect(page).toHaveURL(/\/materials\/.+\?page=\d+/);
  await expect(page.getByText(/quicksort/i).first()).toBeVisible();

  // Out of scope: an honest refusal, no chip. (No filler words on purpose: the
  // fake word-hashing embedder matches "what is the" against tiny files.)
  await page.goBack();
  await page.getByLabel("Your question").fill("Photosynthesis chlorophyll");
  await page.keyboard.press("Enter");
  await expect(page.getByText(/couldn't find this in your uploaded materials/)).toBeVisible();

  // Quiz: answer every question with "I don't know", then see the score.
  await page.getByRole("link", { name: "Quiz", exact: true }).click();
  await page.getByRole("button", { name: "Start quiz" }).click();
  await expect(page.getByText(/Question 1 of \d+/)).toBeVisible({ timeout: 60_000 });
  for (;;) {
    await page.getByRole("button", { name: "I don’t know" }).click();
    const next = page.getByRole("button", { name: /Next question|See my score/ });
    await expect(next).toBeVisible();
    const last = (await next.textContent())?.includes("See my score");
    await next.click();
    if (last) break;
  }
  await expect(page.getByText("Your score")).toBeVisible();
  await expect(page.getByText("0%")).toBeVisible();
});
