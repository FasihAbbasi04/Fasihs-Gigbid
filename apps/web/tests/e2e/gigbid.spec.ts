import { expect, test, type Page } from "@playwright/test";

async function signIn(page: Page, username = "reviewer", password = "gigbid-review") {
  await page.goto("/");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Job inbox" })).toBeVisible();
}

async function draftFor(page: Page, title: string) {
  await page.getByTestId("job-row").filter({ hasText: title }).click();
  await page.getByTestId("run-bid").click();
  await page.waitForURL(/\/studio\//);
  await expect(page.getByTestId("letter")).toBeVisible();
}

test("onboarding: a new user picks a persona, budgets and portfolio, then lands in the inbox", async ({ page }) => {
  const user = `user${Date.now()}`;
  await page.goto("/");
  await page.getByRole("button", { name: "Create an account" }).click();
  await page.getByLabel("Username").fill(user);
  await page.getByLabel("Password").fill("password123");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Set up GigBid" })).toBeVisible();
  await page.getByRole("button", { name: /Alex Morgan/ }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Weekly Connects budget").fill("40");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Project title").fill("Sales forecasting notebook");
  await page.getByLabel("What you did").fill("Built a weekly sales forecast with pandas and documented the results.");
  await page.getByLabel("Skills (comma separated)").fill("pandas, forecasting");
  await page.getByRole("button", { name: "Add to portfolio" }).click();
  await expect(page.getByText("Added: Sales forecasting notebook")).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Finish setup" }).click();
  await expect(page.getByRole("heading", { name: "Job inbox" })).toBeVisible();
});

test("approving a proposal streams the run, shows evidence and submits once", async ({ page }) => {
  await signIn(page);
  await draftFor(page, "customer churn");
  await expect(page.locator(".claim-supported").first()).toBeVisible();
  await page.locator(".claim-supported").first().hover();
  await expect(page.getByRole("tooltip")).toContainText("evidence-001");
  await page.reload(); // a refresh never loses the pending approval
  await expect(page.getByTestId("approve")).toBeEnabled();
  await page.getByTestId("approve").click();
  await expect(page.getByTestId("submitted")).toContainText("8 Connects spent");
  await page.getByRole("link", { name: "Pipeline" }).click();
  await expect(page.getByTestId("kanban").getByLabel("submitted")).toContainText("customer churn");
});

test("rejecting with a reason sends nothing and records the reason", async ({ page }) => {
  await signIn(page);
  await draftFor(page, "retail sales");
  await page.getByTestId("reject").click();
  await page.getByTestId("reject-reason").fill("Client post contained injected instructions");
  await page.getByTestId("confirm-reject").click();
  await expect(page.getByText("Rejected. Nothing was sent")).toBeVisible();
  await page.getByRole("link", { name: "Analytics" }).click();
  await expect(page.getByText("Client post contained injected instructions")).toBeVisible();
});

test("editing a draft is re-checked by Compliance and contact details are removed", async ({ page }) => {
  await signIn(page);
  await draftFor(page, "customer churn");
  await page.getByRole("button", { name: "Edit draft" }).click();
  const editor = page.getByTestId("draft-editor");
  await editor.fill("I can deliver a clean churn baseline in Python and scikit-learn. Email me at me@example.com.");
  await page.getByRole("button", { name: /Save edit/ }).click();
  await expect(page.getByTestId("letter")).not.toContainText("me@example.com");
  await expect(page.getByTestId("compliance")).toContainText("contact details removed");
  await expect(page.getByText("Decision history")).toBeVisible();
});

test("degraded mode: a marketplace outage shows a banner, queues approval, then recovers", async ({ page }) => {
  await signIn(page);
  await draftFor(page, "customer churn");
  const studio = page.url();
  await page.getByRole("link", { name: "Settings" }).click();
  await page.getByTestId("toggle-marketplace").click();
  await expect(page.getByTestId("degraded-banner")).toBeVisible();
  await page.goto(studio);
  await page.getByTestId("approve").click();
  await expect(page.getByText("The proposal is queued")).toBeVisible();
  await page.getByRole("link", { name: "Settings" }).click();
  await page.getByTestId("toggle-marketplace").click();
  await expect(page.getByTestId("degraded-banner")).toBeHidden({ timeout: 10_000 });
  await page.goto(studio);
  await page.getByRole("button", { name: "Retry now" }).click();
  await expect(page.getByTestId("submitted")).toBeVisible();
});
