## useful docker commands


#### Rebuild the containers and run :
```
docker compose up --build -d
```

#### To pause the containers:
```
docker compose stop
```


#### To resume the containers:
```
docker compose start
```

#### To stop and remove all containers,volumes,networks and images:
```
docker compose down -v
```

#### If you want to do it all in one clean sweep including volumes and networks:

```
docker compose down --volumes --rmi all --remove-orphans
docker compose up --build -d
```