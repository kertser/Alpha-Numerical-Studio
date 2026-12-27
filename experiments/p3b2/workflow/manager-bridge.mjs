// Called only by the disposable local Tk replay. Exercise the real desktop and host.
import assert from "node:assert/strict";
import { start, review } from "../../../web/launch.mjs";

const [root, action] = process.argv.slice(2);
await review(
  () => start([root]),
  root,
  true,
  async (page) => {
    const { manager, projectTitle } = await page.evaluate(() => ({
      ...document.documentElement.dataset,
    }));
    assert.equal(manager, "true");
    assert.equal(projectTitle, process.env.STUDIO_MANAGER_TITLE);
    await assert.rejects(
      page.evaluate(() => window.studioCloseProject("invalid")),
      /Unknown project action/,
    );
    if (action === "edit") {
      await page
        .getByRole("button", { name: "3D component", exact: true })
        .first()
        .click();
      await page
        .locator("footer")
        .getByText("r2 saved", { exact: false })
        .waitFor();
    }
    await page.getByTitle("Project actions", { exact: true }).click();
    const choice = action === "save" ? "project-save" : "close-project";
    await page
      .locator('.commandMenu [data-command="' + choice + '"]')
      .click()
      .catch((error) => {
        if (!page.isClosed()) throw error;
      });
  },
);
