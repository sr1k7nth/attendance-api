from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import math
import asyncio


async def scrape_attendance(uid: str, password: str):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context()
        page = await context.new_page()

        url = "https://jssateb.azurewebsites.net/Apps/Login.aspx"
        await page.goto(url, wait_until="domcontentloaded")

        await page.wait_for_selector("#optLoginAsStudent", timeout=15000)
        await page.check("#optLoginAsStudent")
        await page.fill("#txtUserID", uid)
        await page.fill("#txtPassword", password)

        try:
            async with page.expect_navigation(wait_until="networkidle", timeout=15000):
                await page.click("#myBtn")
        except Exception:
            pass

        # Check for login error
        try:
            error_node = await page.query_selector("#divModelValidation_alertmsg")
            if error_node:
                msg = (await error_node.inner_text()).strip().lower()
                if "incorrect user id" in msg or "password" in msg:
                    await browser.close()
                    return None
        except Exception:
            pass

        await page.wait_for_load_state("networkidle")

        # Navigate to attendance page
        await page.wait_for_selector('a[href*="StudentAttendance"]', timeout=15000)
        async with page.expect_navigation(wait_until="networkidle", timeout=15000):
            await page.click('a[href*="StudentAttendance"]')

        await page.wait_for_selector("table.table", timeout=15000)

        # Scrape absent periods
        soup = BeautifulSoup(await page.content(), "lxml")
        table = soup.find("table", {"class": "table"})
        absent_periods = []

        if table:
            table_rows = table.find_all("tr")[1:]
            for row in table_rows:
                day_cell = row.find("td", class_="bg-primary")
                if not day_cell:
                    continue

                day_text = day_cell.get_text(strip=True)
                day_name = "".join(filter(str.isalpha, day_text))
                day_date = day_text[len(day_name):].strip()

                for cell in row.find_all("td")[1:]:
                    for period_info in cell.find_all("div", style="cursor:pointer;", recursive=False):
                        info_divs = period_info.find_all("div", class_="row")
                        if len(info_divs) < 6:
                            continue
                        info_list = [div.get_text(strip=True)
                                     for div in info_divs]
                        if any("absent" in x.lower() for x in info_list):
                            absent_periods.append({
                                "day": day_name,
                                "date": day_date,
                                "course": info_list[0] if info_list else "Unknown",
                                "attendance": "Absent",
                            })

        # Navigate to summary tab
        async with page.expect_navigation(wait_until="networkidle", timeout=15000):
            await page.get_by_role("button", name="Summary").click()

        await page.wait_for_selector("table.fancyTable", timeout=15000)

        soup = BeautifulSoup(await page.content(), "lxml")
        attendance_table = soup.find("table", class_="fancyTable")
        summary = []

        if attendance_table:
            tbody = attendance_table.find("tbody")
            rows = tbody.find_all("tr") if tbody else []
            for row in rows:
                cols = [col.text.strip() for col in row.find_all("td")]
                if len(cols) < 10:
                    continue
                summary.append({
                    "no": cols[1],
                    "code": cols[2],
                    "name": cols[3],
                    "classes": cols[7],
                    "present": cols[8],
                    "percentage": cols[9],
                })

        await browser.close()

        # Calculate totals
        total_classes = sum(int(x["classes"]) for x in summary)
        total_present = sum(int(x["present"]) for x in summary)
        total_avg = round((total_present / total_classes)
                          * 100, 2) if total_classes else 0

        if total_avg >= 85:
            can_miss85 = math.floor(
                (total_present - 0.85 * total_classes) / 0.85)
            need_to_attend85 = 0
        else:
            need_to_attend85 = math.ceil(
                ((0.85 * total_classes) - total_present) / 0.15)
            can_miss85 = 0

        if total_avg >= 75:
            can_miss75 = math.floor(
                (total_present - 0.75 * total_classes) / 0.75)
            need_to_attend75 = 0
        else:
            need_to_attend75 = math.ceil(
                ((0.75 * total_classes) - total_present) / 0.25)
            can_miss75 = 0

        return {
            "summary": summary,
            "absent_periods": absent_periods,
            "total_avg": total_avg,
            "can_miss_85": can_miss85,
            "can_miss_75": can_miss75,
            "need_to_attend_85": need_to_attend85,
            "need_to_attend_75": need_to_attend75,
        }
