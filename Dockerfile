FROM python:3.14
WORKDIR /api
COPY . /api
RUN pip install -r requirements.txt
CMD ["sh", "-c", "python manage.py migrate --noinput && exec python manage.py runserver 0.0.0.0:8000"]