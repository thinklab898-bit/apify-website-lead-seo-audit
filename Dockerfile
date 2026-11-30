FROM apify/actor-python:3.12

# Only runtime dependencies are installed, no browser and no Playwright.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./

CMD ["python", "-m", "src"]
