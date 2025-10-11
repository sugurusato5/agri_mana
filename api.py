import requests
import json
from pprint import pprint

url = "https://api.openweathermap.org/data/2.5/weather?q={city_name}&units=metric&appid={70ccf0db5329397c4216cdc3559fcfbb}"
# xxxxxには取得したAPIキーを入れる
url = url.format(city_name="Tokyo", API_key="70ccf0db5329397c4216cdc3559fcfbb")

jsondata = requests.get(url).json()
pprint(jsondata)
