import csv
import re
from collections import Counter, defaultdict
from datetime import datetime
import time
import requests
from bs4 import BeautifulSoup as BS
import os


class Movies:
    @staticmethod
    def read_csv(path: str, limit=None) -> list[dict[str, str]]:
        rows = []
        with open(path, newline='') as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                if limit is not None and i >= limit:
                    break
                rows.append(row)
        return rows
    
    def __init__(self, path_to_the_file, limit=1000) -> None:
        self.rows = Movies.read_csv(path_to_the_file, limit=limit)

    def dist_by_release(self) -> dict[str, int]:
        """
        The method returns a dict or an OrderedDict where the keys are years and the values are counts. 
        You need to extract years from the titles. Sort it by counts descendingly.
        """
        year_c = Counter()

        for row in self.rows:
            title = row.get('title', '')
            match = re.search(r'\((\d{4})\)$', title)
            if match:
                year = int(match.group(1))
                year_c[year] += 1

        sorted_years = sorted(year_c.items(), key=lambda x: x[1], reverse=True)
        return dict(sorted_years)

    def dist_by_genres(self) -> dict[str, int]:
        """
        The method returns a dict where the keys are genres and the values are counts.
        Sort it by counts descendingly.
        """
        genre_c = Counter()

        for row in self.rows:
            genres_str = row.get('genres', '')
            if not genres_str or genres_str == '(no genres listed)':
                genre_c['(no genres listed)'] += 1
            else:
                genres = [g.strip() for g in genres_str.split('|')]
                for genre in genres:
                    genre_c[genre] += 1

        sorted_genres = sorted(genre_c.items(), key=lambda x: x[1], reverse=True)
        return dict(sorted_genres)

    def most_genres(self, n: int) -> dict[str, int]:
        """
        The method returns a dict with top-n movies where the keys are movie titles and 
        the values are the number of genres of the movie. Sort it by numbers descendingly.
        """
        movie_genre_counts = {}

        for row in self.rows:
            title = row.get('title', '')
            genres_str = row.get('genres', '')

            if not genres_str or genres_str == '(no genres listed)':
                genre_count = 1
            else:
                genres = [g.strip() for g in genres_str.split('|')]
                genre_count = len(genres)

            movie_genre_counts[title] = genre_count

        sorted_movies = sorted(movie_genre_counts.items(), key=lambda x: x[1], reverse=True)[:n]
        return dict(sorted_movies)


class Ratings:
    def __init__(self, path_to_the_file, limit=1000) -> None:
        self.path = path_to_the_file
        self.rows = Movies.read_csv(path_to_the_file, limit=limit)
        movies_obj = Movies('data/movies.csv', limit)
        self.movies_mapping = {row['movieId']: row['title'] for row in movies_obj.rows}

    @staticmethod
    def _mean(vals: list[float]) -> float:
        return sum(vals)/len(vals)

    @staticmethod
    def _median(vals: list[float]) -> float:
        n = len(vals)
        if n == 0:
            return 0
        sorted_vals = sorted(vals)
        mid = n // 2
        if n % 2 == 0:
            return (sorted_vals[mid - 1] + sorted_vals[mid]) / 2
        else:
            return sorted_vals[mid]

    @staticmethod
    def _variance(vals: list[float]) -> float:
        n = len(vals)
        if n < 2:
            return 0
        m = Ratings._mean(vals)
        return sum((x - m) ** 2 for x in vals) / n

    class Movies:
        def __init__(self, parent) -> None:
            self.parent = parent

        def dist_by_year(self) -> dict[int, int]:
            """
            The method returns a dict where the keys are years and the values are counts. 
            Sort it by years ascendingly. You need to extract years from timestamps.
            """
            counter = Counter()
            for r in self.parent.rows:
                ts = r.get('timestamp')
                if ts:
                    try:
                        year = datetime.fromtimestamp(int(ts)).year
                        counter[year] += 1
                    except Exception:
                        continue
            ordered = dict(sorted(counter.items()))
            return ordered
        
        def dist_by_rating(self) -> dict[float, int]:
            """
            The method returns a dict where the keys are ratings and the values are counts.
            Sort it by ratings ascendingly.
            """
            counter = Counter()
            for r in self.parent.rows:
                rating = r.get('rating')
                if rating:
                    try:
                        val = float(rating)
                        counter[val] += 1
                    except Exception:
                        continue
            ordered = dict(sorted(counter.items()))
            return ordered
        
        def top_by_num_of_ratings(self, n: int, movies_mapping=None) -> dict[str, int]:
            """
            The method returns top-n movies by the number of ratings. 
            It is a dict where the keys are movie titles and the values are numbers.
            """
            if movies_mapping is None:
                movies_mapping = self.parent.movies_mapping
            counter = Counter()
            for r in self.parent.rows:
                mid = r.get('movieId')
                counter[mid] += 1
            items = counter.most_common(n)
            result = {}
            for mid, cnt in items:
                title = movies_mapping.get(mid, mid)
                result[title] = cnt
            return result
        
        def top_by_ratings(self, n, metric='average', movies_mapping=None) -> dict[str, float]:
            """
            The method returns top-n movies by the average or median of the ratings.
            It is a dict where the keys are movie titles and the values are metric values.
            """
            if movies_mapping is None:
                movies_mapping = self.parent.movies_mapping
            buckets = defaultdict(list)
            for r in self.parent.rows:
                mid = r.get('movieId')
                try:
                    rating = float(r.get('rating'))
                    buckets[mid].append(rating)
                except Exception:
                    continue
            scored = []
            for mid, vals in buckets.items():
                if vals:
                    val = Ratings._median(vals) if metric=='median' else Ratings._mean(vals)
                    scored.append((mid, round(val, 2)))
            scored.sort(key=lambda x: x[1], reverse=True)
            top = {}
            for mid, val in scored[:n]:
                title = movies_mapping.get(mid, mid)
                top[title] = val
            return top
        
        def top_controversial(self, n, movies_mapping=None) -> dict[str, float]:
            """
            returns top-n movies by the variance of the ratings.
            It is a dict where the keys are movie titles and the values are the variances.
            Sort it by variance descendingly.
            The values should be rounded to 2 decimals.
            """
            if movies_mapping is None:
                movies_mapping = self.parent.movies_mapping
            buckets = defaultdict(list)
            for r in self.parent.rows:
                mid = r.get('movieId')
                try:
                    rating = float(r.get('rating'))
                    buckets[mid].append(rating)
                except Exception:
                    continue
            variances = []
            for mid, vals in buckets.items():
                if len(vals) >= 2:
                    var = Ratings._variance(vals)
                    variances.append((mid, round(var, 2)))
            variances.sort(key=lambda x: x[1], reverse=True)
            top = {}
            for mid, v in variances[:n]:
                title = movies_mapping.get(mid, mid)
                top[title] = v
            return top

    class Users:
        def __init__(self, parent):
            self.parent = parent

        """The 1st returns the distribution of users by the number of ratings made by them."""
        def dist_by_num_ratings(self) -> dict[int, int]:
            user_counts = Counter()
            for r in self.parent.rows:
                uid = r.get('userId')
                user_counts[uid] += 1
            counter = Counter(user_counts.values())
            ordered = dict(sorted(counter.items()))
            return ordered
        
        """The 2nd returns the distribution of users by average or median ratings made by them."""
        def dist_by_user_metric(self, metric='average') -> dict[float, int]:
            user_buckets = defaultdict(list)
            for r in self.parent.rows:
                uid = r.get('userId')
                try:
                    rating = float(r.get('rating'))
                    user_buckets[uid].append(rating)
                except Exception:
                    continue
            metric_counts = Counter()
            for vals in user_buckets.values():
                if vals:
                    m = Ratings._median(vals) if metric == 'median' else Ratings._mean(vals)
                    metric_counts[round(m, 2)] += 1
            ordered = dict(sorted(metric_counts.items()))
            return ordered 

        """The 3rd returns top-n users with the biggest variance of their ratings."""
        def top_users_by_variance(self, n: int) -> dict[str, float]:
            user_buckets = defaultdict(list)
            for r in self.parent.rows:
                uid = r.get('userId')
                try:
                    rating = float(r.get('rating'))
                    user_buckets[uid].append(rating)
                except Exception:
                    continue
            variances = []
            for uid, vals in user_buckets.items():
                if len(vals) >= 2:
                    var = Ratings._variance(vals)
                    variances.append((uid, round(var, 2)))
            variances.sort(key=lambda x: x[1], reverse=True)
            top = dict(variances[:n])
            return top


class Tags:
    def __init__(self, path_to_the_file, limit=1000):
        self.path = path_to_the_file
        self.rows = Movies.read_csv(path_to_the_file, limit=limit)

    def _unique_tags(self) -> set[str]:
        return set(r['tag'].strip() for r in self.rows if r.get('tag'))

    def most_words(self, n: int) -> dict[str, int]:
        """
        returns top-n tags with most words inside. It is a dict 
        where the keys are tags and the values are the number of words inside the tag.
        """
        uniq = self._unique_tags()
        counts = [(t, len(t.split())) for t in uniq]
        counts.sort(key=lambda x: x[1], reverse=True)
        return dict(counts[:n])

    def longest(self, n: int) -> list[str]:
        """
        returns top-n longest tags in terms of the number of characters.
        It is a list of the tags.
        """
        uniq = self._unique_tags()
        arr = sorted(list(uniq), key=lambda t: len(t), reverse=True)
        return arr[:n]

    def most_words_and_longest(self, n: int) -> list[str]:
        """
        returns the intersection between top-n tags with most words inside and 
        top-n longest tags in terms of the number of characters.
        """
        top_words = [t for t, _ in list(self.most_words(n).items())]
        top_long = self.longest(n)
        inter = [t for t in top_words if t in top_long]
        return inter
        
    def most_popular(self, n: int) -> dict[str, int]:
        """
        returns the most popular tags. 
        It is a dict where the keys are tags and the values are the counts.
        """
        counter = Counter(r['tag'].strip() for r in self.rows if r.get('tag'))
        ordered = dict(sorted(counter.items(), key=lambda kv: kv[1], reverse=True))
        return dict(list(ordered.items())[:n])
        
    def tags_with(self, word: str) -> list[str]:
        """
        returns all unique tags that include the word given as the argument.
        """
        word_l = word.lower()
        uniq = self._unique_tags()
        found = [t for t in uniq if word_l in t.lower()]
        found.sort()
        return found
    

class Links:
    def __init__(self, path_to_the_file, movies_path='data/movies.csv', limit=1000):
        self.rows = Movies.read_csv(path_to_the_file, limit=limit)
        self.movies_rows = Movies.read_csv(movies_path, limit=limit)
        self.movie_title_map = {row['movieId']: row['title'] for row in self.movies_rows}
        self.link_map = {}
        self._imdb_cache = {}
        self.rows_parse = self.read_parsed_data('parsed_data.txt', limit=limit)
        
        for row in self.rows:
            movie_id = row['movieId']
            imdb_id = row.get('imdbId', '').strip()
            tmdb_id = row.get('tmdbId', '').strip()
            self.link_map[movie_id] = {
                'imdbId': imdb_id if imdb_id else None,
                'tmdbId': tmdb_id if tmdb_id else None
            }

    def get_imdb_link(self, movie_id: str):
        if movie_id not in self.link_map:
            return None
        imdb_id = self.link_map[movie_id]['imdbId']
        if not imdb_id:
            return None
        imdb_id = f"tt{imdb_id}"
        return f"http://www.imdb.com/title/{imdb_id}/"

    def get_tmdb_link(self, movie_id: str):
        if movie_id not in self.link_map:
            return None
        tmdb_id = self.link_map[movie_id]['tmdbId']
        if not tmdb_id:
            return None
        return f"https://www.themoviedb.org/movie/{tmdb_id}"

    def get_links_by_title(self, title: str):
        """
        Returns dict: {'imdb': url, 'tmdb': url} or None if movie not found.
        """
        movie_id = None
        for mid, t in self.movie_title_map.items():
            if t == title:
                movie_id = mid
                break
        if not movie_id:
            return None
        imdb_link = self.get_imdb_link(movie_id)
        tmdb_link = self.get_tmdb_link(movie_id)
        return {'imdb': imdb_link, 'tmdb': tmdb_link}

### парсинг
    @staticmethod
    def parse_and_save_data():
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        links.save_parsed_data(
        output_file='parsed_data.txt',
        fields=['Director', 'Budget', 'Cumulative Worldwide Gross', 'Runtime', 'Title'],
        limit=1000
    )

    def get_imdb(self, list_of_movies: list[str], list_of_fields: list[str]) -> list[list[any]]:
            """
            Возвращает список списков [movieId, field1, field2, ...] для заданных фильмов.
            Значения парсятся с IMDb через BeautifulSoup и requests.
            Сортируется по movieId по убыванию.
            """
            session = requests.Session()
            session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            })

            result = []

            for movie_id in list_of_movies:
                if hasattr(self, '_imdb_cache') and movie_id in self._imdb_cache:
                    cached = self._imdb_cache[movie_id]
                    row = [movie_id] + [cached.get(f) for f in list_of_fields]
                    result.append(row)
                    continue

                if movie_id not in self.link_map:
                    row = [movie_id] + [None] * len(list_of_fields)
                    result.append(row)
                    continue

                imdb_id = self.link_map[movie_id]['imdbId']
                if not imdb_id:
                    row = [movie_id] + [None] * len(list_of_fields)
                    result.append(row)
                    continue

                if not imdb_id.startswith('tt'):
                    imdb_id = f"tt{imdb_id.zfill(7)}"
                url = f"https://www.imdb.com/title/{imdb_id}/"

                try:
                    response = session.get(url, timeout=20)
                    if response.status_code == 404:
                        print(f'Фильм не найден на IMDb: {url}')
                        row = [movie_id] + [None] * len(list_of_fields)
                        result.append(row)
                        time.sleep(0.5)
                        continue
                        
                    response.raise_for_status()
                    soup = BS(response.text, 'html.parser')
                except requests.exceptions.HTTPError as err:
                    if response.status_code == 404:
                        print(f'Фильм не найден на IMDb: {url}')
                    else:
                        print(f'HTTP ошибка при загрузке {url}: {err}')
                    row = [movie_id] + [None] * len(list_of_fields)
                    result.append(row)
                    time.sleep(0.5)
                    continue
                except Exception as error:
                    print(f'Ошибка загрузки {url}: {error}')
                    row = [movie_id] + [None] * len(list_of_fields)
                    result.append(row)
                    time.sleep(0.5)
                    continue

                row = [movie_id]
                if not hasattr(self, '_imdb_cache'):
                    self._imdb_cache = {}
                if movie_id not in self._imdb_cache:
                    self._imdb_cache[movie_id] = {}

                for field in list_of_fields:
                    value = self._parse_imdb_field(soup, field)
                    row.append(value)
                    self._imdb_cache[movie_id][field] = value

                result.append(row)
                time.sleep(0.5)

            result.sort(key=lambda x: int(x[0]), reverse=True)
            return result

    def _parse_imdb_field(self, soup, field: str):
        """Парсит одно поле с страницы IMDb."""
        try:
            if field == 'Director':
                director_tag = soup.find('li', {'data-testid': 'title-pc-principal-credit'})
                if not director_tag:
                    return None
                links = director_tag.find_all('a', href=re.compile(r'/name/'))
                directors = [link.get_text(strip=True) for link in links]
                return ", ".join(directors) if directors else None

            elif field == 'Budget':
                budget_tag = soup.find('li', {'data-testid': 'title-boxoffice-budget'})
                if not budget_tag:
                    return None
                span = budget_tag.find('span', class_='ipc-metadata-list-item__list-content-item')
                return span.get_text(strip=True) if span else None

            elif field == 'Cumulative Worldwide Gross':
                gross_tag = soup.find('li', {'data-testid': 'title-boxoffice-cumulativeworldwidegross'})
                if not gross_tag:
                    return None
                span = gross_tag.find('span', class_='ipc-metadata-list-item__list-content-item')
                return span.get_text(strip=True) if span else None

            elif field == 'Runtime':
                runtime_tag = soup.find('li', {'data-testid': 'title-techspec_runtime'})
                if not runtime_tag:
                    return None
                div = runtime_tag.find('div', class_='ipc-metadata-list-item__content-container')
                return div.get_text(strip=True) if div else None

            elif field == 'Title':
                title_tag = soup.select_one('h1[data-testid="hero__pageTitle"]')
                return title_tag.get_text(strip=True) if title_tag else None

            else:
                return None

        except Exception:
            return None

#### анализ

    def top_directors(self, n: int) -> dict[str, int]:
        """Возвращает топ-n режиссёров по количеству фильмов (из parsed_data.txt)."""
        directors_count = Counter()
        for row in self.rows_parse:
            director = row.get('Director')
            if director and director != 'None':
                for d in director.split(','):
                    directors_count[d.strip()] += 1
        return dict(directors_count.most_common(n))

    def most_expensive(self, n: int) -> dict[str, int]:
        """Возвращает топ-n фильмов по бюджету (из parsed_data.txt)."""
        budgets = {}
        for row in self.rows_parse:
            budget_str = row.get('Budget')
            title = row.get('Title')
            if not budget_str or budget_str == 'None':
                continue
            clean_budget = re.sub(r"[^\d]", "", budget_str)
            if not clean_budget:
                continue
            try:
                budgets[title] = int(clean_budget)
            except ValueError:
                continue
        return dict(sorted(budgets.items(), key=lambda x: x[1], reverse=True)[:n])

    def most_profitable(self, n: int) -> dict[str, int]:
        """Возвращает топ-n самых прибыльных фильмов (доход - бюджет)."""
        profits = {}
        for row in self.rows_parse:
            budget_str = row.get('Budget')
            gross_str = row.get('Cumulative Worldwide Gross')
            title = row.get('Title')

            if not budget_str or not gross_str or budget_str == 'None' or gross_str == 'None':
                continue

            clean_budget = re.sub(r"[^\d]", "", budget_str)
            clean_gross = re.sub(r"[^\d]", "", gross_str)

            if not clean_budget or not clean_gross:
                continue

            try:
                budget = int(clean_budget)
                gross = int(clean_gross)
                profit = gross - budget
                if profit > 0:
                    profits[title] = profit
            except ValueError:
                continue

        return dict(sorted(profits.items(), key=lambda x: x[1], reverse=True)[:n])

    def longest(self, n: int) -> dict[str, int]:
        """Возвращает топ-n самых длинных фильмов по длительности."""
        runtimes = {}
        for row in self.rows_parse:
            runtime_str = row.get('Runtime')
            title = row.get('Title')

            minutes = self._parse_runtime_to_minutes(runtime_str)
            if minutes:
                runtimes[title] = minutes

        return dict(sorted(runtimes.items(), key=lambda x: x[1], reverse=True)[:n])

    def top_cost_per_minute(self, n: int) -> dict[str, float]:
        """Возвращает топ-n фильмов по стоимости за минуту (бюджет / время)."""
        costs = {}
        for row in self.rows_parse:
            budget_str = row.get('Budget')
            runtime_str = row.get('Runtime')
            title = row.get('Title')

            if not budget_str or not runtime_str or budget_str == 'None' or runtime_str == 'None':
                continue

            clean_budget = re.sub(r"[^\d]", "", budget_str)
            minutes = self._parse_runtime_to_minutes(runtime_str)

            if not clean_budget or not minutes or minutes <= 0:
                continue

            try:
                budget = int(clean_budget)
                costs[title] = round(budget / minutes, 2)
            except ValueError:
                continue

        return dict(sorted(costs.items(), key=lambda x: x[1], reverse=True)[:n])
    
    def save_parsed_data(self, output_file='parsed_data.txt', fields=None, limit=None):

        if fields is None:
            fields = ['Director', 'Budget', 'Cumulative Worldwide Gross', 'Runtime', 'Title']

        movie_ids = [row['movieId'] for row in self.rows]
        if limit:
            movie_ids = movie_ids[:limit]

        data = self.get_imdb(movie_ids, fields)

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("movieId," + ",".join(fields) + "\n")
            for row in data:
                escaped_row = [str(item).replace(',', ';') if item else 'None' for item in row]
                f.write(",".join(escaped_row) + "\n")

        print(f"Данные сохранены в {output_file}")
    
    def read_parsed_data(self, path: str, limit=None) -> list[dict[str, str]]:
        rows = []
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter=",")
            for i, row in enumerate(reader):
                if limit is not None and i >= limit:
                    break
                rows.append(row)
        return rows
    
    def _parse_runtime_to_minutes(self, runtime_str):
        """Преобразует строку Runtime в количество минут (int)."""
        if not runtime_str or runtime_str == 'None':
            return None

        match_paren = re.search(r'\((\d+)\s*min\)', runtime_str)
        if match_paren:
            return int(match_paren.group(1))

        hours = 0
        minutes = 0

        match_hours = re.search(r'(\d+)\s*h', runtime_str)
        match_minutes = re.search(r'(\d+)\s*m', runtime_str)

        if match_hours:
            hours = int(match_hours.group(1))
        if match_minutes:
            minutes = int(match_minutes.group(1))

        total_minutes = hours * 60 + minutes
        return total_minutes if total_minutes > 0 else None
    
class Tests:
    def test_movies_dist_by_release(self):
        movies = Movies('data/movies.csv', limit=100)
        result = movies.dist_by_release()
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, int), "ключи должны быть int"
            assert isinstance(v, int), "значения должны быть int"

    def test_movies_dist_by_genres(self):
        movies = Movies('data/movies.csv', limit=1000)
        result = movies.dist_by_genres()
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, str), "ключи должны быть str"
            assert isinstance(v, int), "значения должны быть int"

    def test_movies_most_genres(self):
        movies = Movies('data/movies.csv', limit=1000)
        result = movies.most_genres(5)
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, str), "ключи должны быть str"
            assert isinstance(v, int), "значения должны быть int"

    def test_ratings_movies_dist_by_year(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.dist_by_year()
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, int), "ключи должны быть int"
            assert isinstance(v, int), "значения должны быть int"

    def test_ratings_movies_top_by_ratings(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.top_by_ratings(5)
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, str), "ключи должны быть str"
            assert isinstance(v, float), "значения должны быть float"

    def test_tags_most_words(self):
        tags = Tags('data/tags.csv', limit=1000)
        result = tags.most_words(5)
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, str), "ключи должны быть str"
            assert isinstance(v, int), "значения должны быть int"

    def test_links_get_imdb_link(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.get_imdb_link('1')
        assert isinstance(result, (str, type(None))), "должен быть строка или None"

    def test_links_top_directors(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.top_directors(5)
        assert isinstance(result, dict), "должен быть dict"
        for k, v in result.items():
            assert isinstance(k, str), "ключи должны быть str"
            assert isinstance(v, int), "значения должны быть int"

    def test_ratings_mean_calculation(self):
        """арифметика 1"""
        assert Ratings._mean([1.0, 2.0, 3.0, 4.0, 5.0]) == 3.0
        assert Ratings._mean([10.0, 20.0, 30.0]) == 20.0
        assert Ratings._mean([5.5]) == 5.5
        assert Ratings._mean([-1.0, 1.0]) == 0.0

    def test_ratings_median_calculation(self):
        """арифметика 2"""
        assert Ratings._median([1.0, 2.0, 3.0, 4.0, 5.0]) == 3.0  # Нечетное количество
        assert Ratings._median([1.0, 2.0, 3.0, 4.0]) == 2.5  # Четное количество (2+3)/2 = 2.5
        assert Ratings._median([5.0]) == 5.0  # Один элемент
        assert Ratings._median([]) == 0  # Пустой список
        assert Ratings._median([1.0, 3.0, 2.0]) == 2.0  # Несортированный список

    def test_ratings_variance_calculation(self):
        """арифметика 3"""
        # Для [1, 2, 3, 4, 5]: среднее = 3, дисперсия = ((1-3)² + (2-3)² + (3-3)² + (4-3)² + (5-3)²) / 5 = 2.0
        assert abs(Ratings._variance([1.0, 2.0, 3.0, 4.0, 5.0]) - 2.0) < 1e-9
        # Для [10, 10, 10]: дисперсия = 0
        assert Ratings._variance([10.0, 10.0, 10.0]) == 0.0
        # Для пустого списка или одного элемента: дисперсия = 0
        assert Ratings._variance([]) == 0.0
        assert Ratings._variance([5.0]) == 0.0

    def test_ratings_movies_dist_by_year(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.dist_by_year()
        assert isinstance(result, dict), "dist_by_year должен возвращать dict"
        years = list(result.keys())
        assert years == sorted(years), "Годы должны быть отсортированы по возрастанию"
        for year, count in result.items():
            assert isinstance(year, int), "Ключи должны быть int (годы)"
            assert isinstance(count, int), "Значения должны быть int (количество)"

    def test_ratings_movies_dist_by_rating(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.dist_by_rating()
        assert isinstance(result, dict), "dist_by_rating должен возвращать dict"
        ratings_list = list(result.keys())
        assert ratings_list == sorted(ratings_list), "Рейтинги должны быть отсортированы по возрастанию"
        for rating, count in result.items():
            assert isinstance(rating, float), "Ключи должны быть float (рейтинги)"
            assert isinstance(count, int), "Значения должны быть int (количество)"

    def test_ratings_movies_top_by_num_of_ratings(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.top_by_num_of_ratings(5)
        assert isinstance(result, dict), "top_by_num_of_ratings должен возвращать dict"
        assert len(result) <= 5, "Должно быть не более n элементов"
        for title, count in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(count, int), "Значения должны быть int (количество рейтингов)"

    def test_ratings_movies_top_by_ratings(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.top_by_ratings(5)
        assert isinstance(result, dict), "top_by_ratings должен возвращать dict"
        scores = list(result.values())
        assert scores == sorted(scores, reverse=True), "Рейтинги должны быть отсортированы по убыванию"
        for title, score in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(score, float), "Значения должны быть float (средний рейтинг)"

    def test_ratings_movies_top_controversial(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        movies = ratings.Movies(ratings)
        result = movies.top_controversial(5)
        assert isinstance(result, dict), "top_controversial должен возвращать dict"
        variances = list(result.values())
        assert variances == sorted(variances, reverse=True), "Дисперсии должны быть отсортированы по убыванию"
        for title, variance in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(variance, float), "Значения должны быть float (дисперсия)"

    def test_ratings_users_dist_by_num_ratings(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        users = ratings.Users(ratings)
        result = users.dist_by_num_ratings()
        assert isinstance(result, dict), "dist_by_num_ratings должен возвращать dict"
        counts = list(result.keys())
        assert counts == sorted(counts), "Количество рейтингов должно быть отсортировано по возрастанию"
        for num_ratings, count in result.items():
            assert isinstance(num_ratings, int), "Ключи должны быть int (количество рейтингов)"
            assert isinstance(count, int), "Значения должны быть int (количество пользователей)"

    def test_ratings_users_dist_by_user_metric(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        users = ratings.Users(ratings)
        result = users.dist_by_user_metric('average')
        assert isinstance(result, dict), "dist_by_user_metric должен возвращать dict"
        metrics = list(result.keys())
        assert metrics == sorted(metrics), "Метрики должны быть отсортированы по возрастанию"
        for metric, count in result.items():
            assert isinstance(metric, float), "Ключи должны быть float (средний рейтинг)"
            assert isinstance(count, int), "Значения должны быть int (количество пользователей)"

    def test_ratings_users_top_users_by_variance(self):
        ratings = Ratings('data/ratings.csv', limit=1000)
        users = ratings.Users(ratings)
        result = users.top_users_by_variance(5)
        assert isinstance(result, dict), "top_users_by_variance должен возвращать dict"
        variances = list(result.values())
        assert variances == sorted(variances, reverse=True), "Дисперсии должны быть отсортированы по убыванию"
        for user_id, variance in result.items():
            assert isinstance(user_id, str), "Ключи должны быть str (ID пользователей)"
            assert isinstance(variance, float), "Значения должны быть float (дисперсия)"

    def test_tags_most_words(self):
        tags = Tags('data/tags.csv', limit=1000)
        result = tags.most_words(5)
        assert isinstance(result, dict), "most_words должен возвращать dict"
        word_counts = list(result.values())
        assert word_counts == sorted(word_counts, reverse=True), "Должно быть отсортировано по убыванию количества слов"
        for tag, count in result.items():
            assert isinstance(tag, str), "Ключи должны быть str (теги)"
            assert isinstance(count, int), "Значения должны быть int (количество слов)"

    def test_tags_longest(self):
        tags = Tags('data/tags.csv', limit=1000)
        result = tags.longest(5)
        assert isinstance(result, list), "longest должен возвращать list"
        lengths = [len(tag) for tag in result]
        assert lengths == sorted(lengths, reverse=True), "Должно быть отсортировано по убыванию длины"
        for tag in result:
            assert isinstance(tag, str), "Элементы должны быть str (теги)"

    def test_tags_most_words_and_longest(self):
        tags = Tags('data/tags.csv', limit=1000)
        result = tags.most_words_and_longest(5)
        assert isinstance(result, list), "most_words_and_longest должен возвращать list"
        for tag in result:
            assert isinstance(tag, str), "Элементы должны быть str (теги)"
        # Проверяем, что все теги из результата есть в обоих топах
        top_words_tags = list(tags.most_words(5).keys())
        top_long_tags = tags.longest(5)
        for tag in result:
            assert tag in top_words_tags, "Тег должен быть в топе по количеству слов"
            assert tag in top_long_tags, "Тег должен быть в топе по длине"

    def test_tags_most_popular(self):
        tags = Tags('data/tags.csv', limit=1000)
        result = tags.most_popular(5)
        assert isinstance(result, dict), "most_popular должен возвращать dict"
        counts = list(result.values())
        assert counts == sorted(counts, reverse=True), "Должно быть отсортировано по убыванию популярности"
        for tag, count in result.items():
            assert isinstance(tag, str), "Ключи должны быть str (теги)"
            assert isinstance(count, int), "Значения должны быть int (количество)"

    def test_tags_tags_with(self):
        tags = Tags('data/tags.csv', limit=1000)
        result = tags.tags_with("funny")
        assert isinstance(result, list), "tags_with должен возвращать list"
        assert result == sorted(result), "Должно быть отсортировано по алфавиту"
        for tag in result:
            assert isinstance(tag, str), "Элементы должны быть str (теги)"
            assert "funny" in tag.lower(), "Все теги должны содержать искомое слово"

    def test_links_get_imdb_link(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.get_imdb_link('1')
        assert isinstance(result, (str, type(None))), "Должен возвращать строку или None"
        if result is not None:
            assert result.startswith("http://www.imdb.com/title/tt"), "Ссылка должна начинаться с правильного префикса"

    def test_links_get_tmdb_link(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.get_tmdb_link('1')
        assert isinstance(result, (str, type(None))), "Должен возвращать строку или None"
        if result is not None:
            assert result.startswith("https://www.themoviedb.org/movie/"), "Ссылка должна начинаться с правильного префикса"

    def test_links_get_links_by_title(self):
        """Проверка get_links_by_title: возвращает dict или None"""
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        # Проверяем с существующим фильмом
        result = links.get_links_by_title('Toy Story (1995)')
        if result is not None:
            assert isinstance(result, dict), "Должен возвращать dict"
            assert 'imdb' in result, "Должен содержать ключ 'imdb'"
            assert 'tmdb' in result, "Должен содержать ключ 'tmdb'"
            assert isinstance(result['imdb'], (str, type(None))), "imdb должен быть строкой или None"
            assert isinstance(result['tmdb'], (str, type(None))), "tmdb должен быть строкой или None"
        
        # Проверяем с несуществующим фильмом
        result = links.get_links_by_title('Nonexistent Movie Title 123')
        assert result is None, "Для несуществующего фильма должен возвращать None"

    def test_links_save_parsed_data_creates_file(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=10)
        output_file = 'test_parsed_data.txt'
        links.save_parsed_data(output_file=output_file, limit=5)
        
        assert os.path.exists(output_file), "Файл должен быть создан"
        
        with open(output_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            assert len(lines) > 1, "Файл должен содержать заголовок и данные"
            header = lines[0].strip()
            expected_fields = ['movieId', 'Director', 'Budget', 'Cumulative Worldwide Gross', 'Runtime', 'Title']
            assert header == ','.join(expected_fields), "Заголовок должен содержать правильные поля"
        
        # Очищаем тестовый файл
        os.remove(output_file)

    def test_links_read_parsed_data_returns_list_of_dicts(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        # Создаем тестовый файл
        test_file = 'test_data.txt'
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write("movieId,Director,Budget\n")
            f.write("1,Steven Spielberg,$1000000\n")
            f.write("2,James Cameron,$2000000\n")
        
        result = links.read_parsed_data(test_file, limit=2)
        assert isinstance(result, list), "Должен возвращать список"
        assert len(result) == 2, "Должно быть 2 записи"
        for row in result:
            assert isinstance(row, dict), "Каждый элемент должен быть словарем"
            assert 'movieId' in row, "Должно содержать movieId"
            assert 'Director' in row, "Должно содержать Director"
            assert 'Budget' in row, "Должно содержать Budget"
    
        os.remove(test_file)

    def test_links_top_directors_returns_dict(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.top_directors(5)
        assert isinstance(result, dict), "top_directors должен возвращать dict"
        assert len(result) <= 5, "Должно быть не более n элементов"
        for director, count in result.items():
            assert isinstance(director, str), "Ключи должны быть str (имена режиссеров)"
            assert isinstance(count, int), "Значения должны быть int (количество фильмов)"

    def test_links_most_expensive_returns_dict(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.most_expensive(5)
        assert isinstance(result, dict), "most_expensive должен возвращать dict"
        budgets = list(result.values())
        assert budgets == sorted(budgets, reverse=True), "Должно быть отсортировано по убыванию бюджета"
        for title, budget in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(budget, int), "Значения должны быть int (бюджет)"

    def test_links_most_profitable_returns_dict(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.most_profitable(5)
        assert isinstance(result, dict), "most_profitable должен возвращать dict"
        profits = list(result.values())
        assert profits == sorted(profits, reverse=True), "Должно быть отсортировано по убыванию прибыли"
        for title, profit in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(profit, int), "Значения должны быть int (прибыль)"

    def test_links_longest_returns_dict(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.longest(5)
        assert isinstance(result, dict), "longest должен возвращать dict"
        durations = list(result.values())
        assert durations == sorted(durations, reverse=True), "Должно быть отсортировано по убыванию длительности"
        for title, duration in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(duration, int), "Значения должны быть int (длительность в минутах)"

    def test_links_top_cost_per_minute_returns_dict(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        result = links.top_cost_per_minute(5)
        assert isinstance(result, dict), "top_cost_per_minute должен возвращать dict"
        costs = list(result.values())
        assert costs == sorted(costs, reverse=True), "Должно быть отсортировано по убыванию стоимости за минуту"
        for title, cost in result.items():
            assert isinstance(title, str), "Ключи должны быть str (названия фильмов)"
            assert isinstance(cost, float), "Значения должны быть float (стоимость за минуту)"

    def test_links_parse_runtime_to_minutes(self):
        links = Links('data/links.csv', 'data/movies.csv', limit=1000)
        
        # Тесты для разных форматов
        assert links._parse_runtime_to_minutes("2h 30m") == 150, "2 часа 30 минут = 150 минут"
        assert links._parse_runtime_to_minutes("1h 15m") == 75, "1 час 15 минут = 75 минут"
        assert links._parse_runtime_to_minutes("45m") == 45, "45 минут = 45 минут"
        assert links._parse_runtime_to_minutes("3h") == 180, "3 часа = 180 минут"
        assert links._parse_runtime_to_minutes("(120 min)") == 120, "Формат (120 min) = 120 минут"
        assert links._parse_runtime_to_minutes(None) is None, "None должен возвращать None"
        assert links._parse_runtime_to_minutes("None") is None, "Строка 'None' должна возвращать None"

# python -m pytest movielens_analysis.py -v -- запустить pytest
# python movielens_analysis.py -- запустить парсинг и сохранить в parsed_data.txt