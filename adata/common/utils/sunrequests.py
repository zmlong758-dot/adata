# -*- coding: utf-8 -*-
"""
代理:https://jahttp.zhimaruanjian.com/getapi/

@desc: adata 请求工具类
@author: 1nchaos
@time:2023/3/30
@log: 封装请求次数
"""

import threading
import time
from urllib.parse import urlparse

import requests


class SunProxy(object):
    _data = {}
    _instance_lock = threading.Lock()

    def __init__(self):
        pass

    def __new__(cls, *args, **kwargs):
        if not hasattr(SunProxy, "_instance"):
            with SunProxy._instance_lock:
                if not hasattr(SunProxy, "_instance"):
                    SunProxy._instance = object.__new__(cls)

    @classmethod
    def set(cls, key, value):
        cls._data[key] = value

    @classmethod
    def get(cls, key):
        return cls._data.get(key)

    @classmethod
    def delete(cls, key):
        if key in cls._data:
            del cls._data[key]


class RateLimiter(object):
    """
    频率限制器，基于域名的请求频率控制
    """
    def __init__(self):
        self._lock = threading.Lock()
        self._domain_requests = {}
        self._default_limit = 30  # 默认每分钟30次请求
        self._domain_limits = {}  # 域名特定的限制

    def set_limit(self, domain, limit):
        """
        设置特定域名的请求限制
        :param domain: 域名
        :param limit: 每分钟请求次数限制
        """
        with self._lock:
            self._domain_limits[domain] = limit

    def get_limit(self, domain):
        """
        获取域名的请求限制
        :param domain: 域名
        :return: 每分钟请求次数限制
        """
        return self._domain_limits.get(domain, self._default_limit)

    def wait_if_needed(self, domain):
        """
        检查并等待，确保不超过频率限制
        :param domain: 域名
        """
        current_time = time.time()
        one_minute_ago = current_time - 60

        with self._lock:
            if domain not in self._domain_requests:
                self._domain_requests[domain] = []

            # 清理一分钟前的请求记录
            self._domain_requests[domain] = [t for t in self._domain_requests[domain] if t > one_minute_ago]

            # 获取当前域名的限制
            limit = self.get_limit(domain)

            # 如果请求次数已达上限，等待到一分钟后
            if len(self._domain_requests[domain]) >= limit:
                wait_time = 60 - (current_time - self._domain_requests[domain][0])
                if wait_time > 0:
                    time.sleep(wait_time)
                # 清理并重新开始计时
                self._domain_requests[domain] = []

            # 记录本次请求时间
            self._domain_requests[domain].append(current_time)


class SunRequests(object):
    def __init__(self, sun_proxy: SunProxy = None) -> None:
        super().__init__()
        self.sun_proxy = sun_proxy
        self.rate_limiter = RateLimiter()

    def set_rate_limit(self, domain, limit):
        """
        设置特定域名的请求频率限制
        :param domain: 域名
        :param limit: 每分钟请求次数限制
        """
        self.rate_limiter.set_limit(domain, limit)

    def request(self, method='get', url=None, times=3, retry_wait_time=1588, proxies=None, wait_time=None, **kwargs):
        """
        简单封装的请求，参考requests，增加循环次数和次数之间的等待时间
        :param proxies: 代理配置
        :param method: 请求方法： get；post
        :param url: url
        :param times: 次数，int
        :param retry_wait_time: 重试等待时间，毫秒
        :param wait_time: 等待时间：毫秒；表示每个请求的间隔时间，在请求之前等待sleep，主要用于防止请求太频繁的限制。
        :param kwargs: 其它 requests 参数，用法相同
        :return: res
        """
        # 1. 解析URL获取域名
        parsed_url = urlparse(url)
        domain = parsed_url.netloc

        # 2. 检查频率限制
        self.rate_limiter.wait_if_needed(domain)

        # 3. 获取设置代理
        proxies = self.__get_proxies(proxies)
        # 4. 请求数据结果
        res = None
        for i in range(times):
            if wait_time:
                time.sleep(wait_time / 1000)
            res = requests.request(method=method, url=url, proxies=proxies, **kwargs)
            if res.status_code in (200, 404):
                return res
            time.sleep(retry_wait_time / 1000)
            if i == times - 1:
                return res
        return res

    def __get_proxies(self, proxies):
        """
        获取代理配置
        """
        if proxies is None:
            proxies = {}
        is_proxy = SunProxy.get('is_proxy')
        ip = SunProxy.get('ip')
        proxy_url = SunProxy.get('proxy_url')
        if not ip and is_proxy and proxy_url:
            ip = requests.get(url=proxy_url).text.replace('\r\n', '') \
                .replace('\r', '').replace('\n', '').replace('\t', '')
        if is_proxy and ip:
            proxies = {'https': f"http://{ip}", 'http': f"http://{ip}"}
        return proxies


sun_requests = SunRequests()
