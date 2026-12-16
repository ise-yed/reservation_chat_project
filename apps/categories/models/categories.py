from django.core.cache import cache
from django.db import models
from django.utils.text import slugify
from apps.common.models import BaseModel

CATEGORY_LIST_CACHE_KEY = "categories:active:list"


class Category(BaseModel):
    """Model for categorizing medical specialties."""
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "categories"
        ordering = ["name"]
        verbose_name_plural = "Categories"
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["is_active"]),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name, allow_unicode=True)
        super().save(*args, **kwargs)
        cache.delete(CATEGORY_LIST_CACHE_KEY)

    def delete(self, *args, **kwargs):
        result = super().delete(*args, **kwargs)
        cache.delete(CATEGORY_LIST_CACHE_KEY)
        return result

    def __str__(self):
        return self.name
