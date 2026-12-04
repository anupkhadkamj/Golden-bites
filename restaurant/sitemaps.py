"""XML Sitemap definition for public Golden Bite pages."""

from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class StaticPagesSitemap(Sitemap):
    changefreq = "weekly"

    def items(self):
        return [
            ("restaurant:home", 1.0, "weekly"),
            ("restaurant:menu", 0.9, "daily"),
            ("restaurant:reservation", 0.9, "weekly"),
            ("restaurant:about", 0.8, "monthly"),
            ("restaurant:gallery", 0.8, "weekly"),
            ("restaurant:videos", 0.7, "weekly"),
            ("restaurant:contact", 0.8, "monthly"),
            ("restaurant:privacy", 0.3, "yearly"),
            ("restaurant:terms", 0.3, "yearly"),
            ("restaurant:cookies", 0.3, "yearly"),
            ("restaurant:html_sitemap", 0.4, "monthly"),
        ]

    def location(self, item):
        return reverse(item[0])

    def priority(self, item):
        return item[1]

    def changefreq(self, item):
        return item[2]
