from django.db import models


class Client(models.Model):
    name = models.CharField(max_length=100, unique=True)
    business_description = models.TextField()

    def __str__(self):
        return self.name


class Lead(models.Model):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, null=True, blank=True)
    message = models.TextField()
    email = models.EmailField(null=True, blank=True)
    phone = models.CharField(max_length=20, null=True, blank=True)
    response = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=10, default="cold")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.message


# Create your models here.
