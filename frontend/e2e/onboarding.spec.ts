import { test, expect } from "@playwright/test";

test.describe("Complete Student Onboarding Journey", () => {
  test.beforeEach(async ({ page }) => {
    // Start from login page
    await page.goto("/login");
  });

  test("New student: signup → onboarding → dashboard → learn", async ({ page }) => {
    // 1. Sign up
    await page.click('text="Create one"');
    await expect(page).toHaveURL("/register");

    const testEmail = `test${Date.now()}@example.com`;
    await page.fill("#register-name", "Test Student");
    await page.fill("#register-email", testEmail);
    await page.fill("#register-password", "TestPass123");
    await page.fill("#register-confirm-password", "TestPass123");
    await page.click('button:has-text("Create Account")');

    // Should redirect to onboarding
    await expect(page).toHaveURL("/onboarding");

    // 2. Onboarding Step 1: Education Level
    await expect(page.locator("h2")).toContainText("What class are you studying in?");
    await page.click('text="Class 8"');
    await page.click('button:has-text("Continue")');

    // 3. Onboarding Step 2: Board Selection
    await expect(page.locator("h2")).toContainText("Which education board do you study under?");
    await page.click('text="STATE_BOARD"');
    await page.click('button:has-text("Continue")');

    // 4. Onboarding Step 3: State Selection
    await expect(page.locator("h3")).toContainText("Which state board?");
    // Wait for states to load
    await page.waitForSelector('text="Maharashtra"');
    await page.click('text="Maharashtra"');
    await page.click('button:has-text("Continue")');

    // 5. Onboarding Step 4: Subjects (should load automatically)
    await expect(page.locator("h2")).toContainText("Your Subjects");
    // Wait for subjects to load
    await page.waitForSelector('text="Mathematics"');
    await page.click('button:has-text("Continue")');

    // 6. Onboarding Step 5: Strong Subjects
    await expect(page.locator("h2")).toContainText("Which subjects are you strongest in?");
    await page.click('text="Mathematics"');
    await page.click('button:has-text("Continue")');

    // 7. Onboarding Step 6: Weak Subjects
    await expect(page.locator("h2")).toContainText("Which subjects do you find difficult?");
    await page.click('text="Science"');
    await page.click('button:has-text("Continue")');

    // 8. Onboarding Step 7: Learning Objectives
    await expect(page.locator("h2")).toContainText("What are your learning goals?");
    await page.click('text="School Exams"');
    await page.click('button:has-text("Continue")');

    // 9. Onboarding Step 8: Preferences
    await expect(page.locator("h2")).toContainText("How do you like to learn?");
    await page.click('text="English"');
    await page.click('text="Simple Explanations"');
    await page.click('text="30 minutes"');
    await page.click('text="Standard"');
    await page.click('button:has-text("Continue")');

    // 10. Onboarding Step 9: Existing Knowledge
    await expect(page.locator("h2")).toContainText("What is your current knowledge level?");
    await page.click('text="Some Basics"');
    await page.click('button:has-text("Complete Setup")');

    // Should show completion and redirect to dashboard
    await expect(page.locator("text=Welcome to EduMentorAI")).toBeVisible({ timeout: 10000 });
    await expect(page).toHaveURL("/dashboard");

    // 11. Dashboard should show user info
    await expect(page.locator("text=Welcome back")).toBeVisible();
    await expect(page.locator("text=Class 8")).toBeVisible();
    await expect(page.locator("text=STATE_BOARD")).toBeVisible();
    await expect(page.locator("text=Maharashtra")).toBeVisible();

    // 12. Navigate to Learn
    await page.click('a:has-text("Learn")');
    await expect(page).toHaveURL("/learn");

    // 13. Learn page should show curriculum hierarchy
    await expect(page.locator("h2")).toContainText("Choose Your Board");
    await page.click('text="STATE_BOARD"');
    await page.click('text="Maharashtra"');
    await expect(page.locator("h2")).toContainText("Subjects");

    // Click on a subject
    await page.click('text="Mathematics"');
    await expect(page.locator("h2")).toContainText("Mathematics — Chapters");

    // Click on a chapter
    await page.locator('button:has-text("Chapter")').first().click();
    await expect(page.locator("h2")).toContainText("Topics");

    // Click on a topic
    await page.locator('button:has-text("Topic")').first().click();
    await expect(page.locator("h2")).toContainText("Concepts");
  });

  test("Others education level skips board and subjects", async ({ page }) => {
    // Sign up
    await page.click('text="Create one"');
    const testEmail = `test${Date.now()}@example.com`;
    await page.fill("#register-name", "Test Student");
    await page.fill("#register-email", testEmail);
    await page.fill("#register-password", "TestPass123");
    await page.fill("#register-confirm-password", "TestPass123");
    await page.click('button:has-text("Create Account")');

    // Select "Others"
    await page.click('text="Others"');
    await page.click('button:has-text("Continue")');

    // Should skip to Learning Objectives (no board, state, subjects steps)
    await expect(page.locator("h2")).toContainText("What are your learning goals?");
  });
});

test.describe("Auth Flow", () => {
  test("Login with valid credentials", async ({ page }) => {
    // First register a user
    await page.goto("/register");
    const testEmail = `login${Date.now()}@example.com`;
    await page.fill("#register-name", "Login Test");
    await page.fill("#register-email", testEmail);
    await page.fill("#register-password", "TestPass123");
    await page.fill("#register-confirm-password", "TestPass123");
    await page.click('button:has-text("Create Account")');

    // Complete onboarding quickly
    await page.click('text="Class 8"');
    await page.click('button:has-text("Continue")');
    await page.click('text="CBSE"');
    await page.click('button:has-text("Continue")');
    await page.waitForSelector('text="Mathematics"');
    await page.click('button:has-text("Continue")');
    await page.click('text="Mathematics"');
    await page.click('button:has-text("Continue")');
    await page.click('text="Science"');
    await page.click('button:has-text("Continue")');
    await page.click('text="School Exams"');
    await page.click('button:has-text("Continue")');
    await page.click('text="English"');
    await page.click('text="Simple Explanations"');
    await page.click('text="30 minutes"');
    await page.click('text="Standard"');
    await page.click('button:has-text("Continue")');
    await page.click('text="Some Basics"');
    await page.click('button:has-text("Complete Setup")');

    // Wait for redirect to dashboard
    await expect(page).toHaveURL("/dashboard");

    // Logout
    await page.click('button:has-text("Sign out")');
    await expect(page).toHaveURL("/login");

    // Login again
    await page.fill("#login-email", testEmail);
    await page.fill("#login-password", "TestPass123");
    await page.click('button:has-text("Sign In")');
    await expect(page).toHaveURL("/dashboard");
  });

  test("Forgot password flow", async ({ page }) => {
    await page.goto("/login");
    await page.click('text="Forgot password?"');
    await expect(page).toHaveURL("/forgot-password");

    await page.fill("#forgot-email", "test@example.com");
    await page.click('button:has-text("Send Reset Link")');
    await expect(page.locator("text=Reset email sent")).toBeVisible();
  });
});

test.describe("Theme Toggle", () => {
  test("Theme toggle cycles through light, dark, system", async ({ page }) => {
    await page.goto("/login");
    
    // Find theme toggle button
    const themeToggle = page.locator('button[aria-label*="theme"]');
    
    // Default should be system
    // Click to cycle
    await themeToggle.click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    
    await themeToggle.click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    
    await themeToggle.click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "system");
  });
});