from infix import Infix
from dataclasses import dataclass
import operator
from functools import reduce
import asyncio
from itertools import islice

# =================================================================================================================== #
# Основные классы
# =================================================================================================================== #

class Monad:
    @staticmethod
    def point(a):
        raise NotImplementedError
    
    def bind(self, fM):
        raise NotImplementedError
    
    def map(self, f):
        return self.bind(lambda x: self.point(f(x)))
        
    def join(self):
        return self.bind(lambda x: x)
    
    def ap(self, m):
        return self.bind(lambda f: m.map(f))
    
    def lift2(self, op, m):
        return self.map(lambda x: lambda y: op(x, y)).ap(m)

    @staticmethod
    def map0(a, m): 
        return m.bind(lambda _: m.__class__.point(a))

    @staticmethod
    def ap0(ma, mb):
        return mb.bind(lambda _: ma)


@dataclass
class Monoid:
    mempty: object

    def mappend(self, other):
        raise NotImplementedError
    

class Functor:
    def map(self, f):
        raise NotImplemented
    

class Applicative(Functor):
    @staticmethod
    def point(a):
        raise NotImplemented
    
    def ap(self, other):
        raise NotImplemented
    
    def map(self, f):
        return self.point(f).ap(self)
    

class MonoidalFunctor(Functor):
    @classmethod
    def unit(cls):
        raise NotImplemented

    def tupled(self, y):
        raise NotImplemented

    @classmethod
    def point(cls, a):
        return (lambda _: a) <<fmap>> cls.unit()

    def ap(self, other):
        return (lambda x, y: x(y)) <<fmap>> self.tupled(other)

    def map(self, f):
        return self.point(f).ap(self)

    def tupled(self, y):
        return curry2(tuple_conv) <<fmap>> self <<ap>> y

    def scream(self, y):
        if isinstance(self, ApplicativeBuilder):
            return ApplicativeBuilder(self.value.tupled(y))
        return ApplicativeBuilder(self.tupled(y))
    

@dataclass
class ApplicativeBuilder(MonoidalFunctor):
    value: object

    @classmethod
    def unit(cls):
        return cls.unit()

    def __call__(self, f):
        return (lambda x: reduce(f, x)) <<fmap>> self.value

# =================================================================================================================== #
# Maybe и Either
# =================================================================================================================== #

class Maybe(Monad, Applicative, MonoidalFunctor):
    ERROR_TYPES = (BaseException, Warning, type(None))

    def unwrap(self):
        if isinstance(self, Nil):
            return self
        return self.value  
    
    @classmethod
    def unit(cls):
        return Some(())

    @staticmethod
    def point(a):
        if isinstance(a, Maybe.ERROR_TYPES) or isinstance(a, Nil):
            return Nil()
        return Some(a)
    
    def bind(self, f):
        a = self.unwrap()
        if isinstance(a, Nil):
            return a
        return f(a)


class Some(Maybe):
    def __init__(self, a):
        self.value = a
    def __repr__(self):
        return f"Some({self.value})"


class Nil(Maybe):
    def __repr__(self):
        return "Nil"


class Either(Monad):
    ERROR_TYPES = (BaseException, Warning, type(None))
    
    def unwrap(self):
        return self.value
    
    @staticmethod
    def point(a):
        if isinstance(a, Either.ERROR_TYPES):
            return Right(a)
        return Left(a)

    def bind(self, f):
        if isinstance(self, Right):
            return self
        try:
            return f(self.unwrap())
        except Exception as e:
            return Right(e)


class Left(Either):
    def __init__(self, a):
        self.value = a
    def __repr__(self):
        return f"Left({self.value})"


class Right(Either):
    def __init__(self, a):
        self.value = a
    def __repr__(self):
        return f"Right({self.value})"

# =================================================================================================================== #
# Infix операторы и каррирование
# =================================================================================================================== #

bind = Infix(lambda x, y: x.bind(y))
ap   = Infix(lambda x, y: x.ap(y))
fmap = Infix(lambda x, y: y.map(x))

def curry2(func):
    return lambda x: lambda y: func(x, y)

def curry(f, n=None, *args):
    if n is None:
        n = f.__code__.co_argcount
    if n == 0:
        return f(*args)
    return lambda x: curry(f, n-1, *(args + (x,)))

# =================================================================================================================== #
# Person Validation
# =================================================================================================================== #

@dataclass
class Person:
    name: str
    age: int

def validateName(name):
    if name == "": 
        return Nil()
    return Some(name)

def validateAge(age):
    if age < 18:
        return Nil()
    return Some(age)

def validateNameE(name):
    if name == "":
        return Right("Empty name")
    return Left(name)

def validateAgeE(age):
    if age < 18:
        return Right("Age < 18!")
    return Left(age)

def validatePerson(name, age):
    return curry2(Person) <<fmap>> validateName(name) <<ap>> validateAge(age)

def validatePersonE(name, age):
    return curry2(Person) <<fmap>> validateNameE(name) <<ap>> validateAgeE(age)

# =================================================================================================================== #
# ZipList
# =================================================================================================================== #

def repeat(*x):
    while True:
        for i in x:
            yield i

def zipWith(fn, it1, it2):
    for x, y in zip(it1, it2):
        yield fn(x, y)

class ZipList(Applicative):
    def __init__(self, values):
        self.values = values
    @staticmethod
    def point(*args):
        return ZipList(repeat(*args))
    def ap(self, other):
        return ZipList(zipWith(lambda x, y: x(y), self.values, other.values))

def take(iterable, n):
    return list(islice(iterable, n))

# =================================================================================================================== #
# Кортежи и ApplicativeBuilder
# =================================================================================================================== #

def tuple_conv(*args):
    if len(args) <= 2:
        return args
    return args[0], tuple_conv(*args[1:]) 

æ = Infix(lambda x, y: x.scream(y))

# =================================================================================================================== #
# Future Monad
# =================================================================================================================== #

class FutureM(Monad):

    @staticmethod
    def point(a):        
        return Coro(asyncio.create_task(a()))
    
    async def unwrap(self):
        return await self.task
    
    def bind(self, other):
        async def bound():
            result = await self.task
            return await other(result).unwrap()
        return Coro(asyncio.create_task(bound()))
    
    def then(self, afunc):
        return self.map(lambda x: lambda: afunc(*x))

@dataclass
class Coro(FutureM):
    task: asyncio.Task

# =================================================================================================================== #
# Тесты
# =================================================================================================================== #

print((lambda x: x * 2) <<fmap>> Maybe.point(5))
print((lambda x: x * 2) <<fmap>> Maybe.point(None))
print(Maybe.point(5) <<bind>> (lambda x: Nil()))
print(Some(Some(5)).join())
print(Some(10).lift2(operator.add, Some(20)))
print(curry2(operator.add) <<fmap>> Some(10) <<ap>> Some(20))
print(Some(1).lift2(operator.sub, Nil()))
print(Nil().lift2(operator.add, Some(1))) 
print((lambda x: 4 / x) <<fmap>> Either.point(0))
print((lambda x: x + 2) <<fmap>> Either.point(1))
print(curry2(operator.add) <<fmap>> Left(1) <<ap>> Left(3))
print(curry2(operator.add) <<fmap>> Left(1) <<ap>> Right(3))
print(curry2(operator.floordiv) <<fmap>> Left(1) <<ap>> Left(0))
print(curry2(operator.floordiv) <<fmap>> Right(1) <<ap>> Left(0))
print(Left(1).lift2(operator.add, Left(2)))
print(Left(1).lift2(operator.floordiv, Left(0)))
print(Right(1).lift2(operator.add, Left(2)))
print(Left(1).lift2(operator.add, Right(2)))


print(validatePerson("a", 20))
print(validatePerson("", 21))
print(validatePerson("b", 17))
print(validatePerson("", 10))

print(validatePersonE("a", 20))
print(validatePersonE("", 21))
print(validatePersonE("b", 17))
print(validatePersonE("", 10))

toUpper = lambda s: s.upper()

print(validateAge(19) <<bind>> (lambda _: toUpper <<fmap>> validateName("abc")))

left_fmap = Infix(lambda x, y: Monad.map0(x, y))
left_ap   = Infix(lambda x, y: Monad.ap0(x, y))

print(toUpper <<fmap>> validateName("abc") <<left_ap>> validateAge(18))
print(toUpper <<left_fmap>> validateAge(19) <<ap>> validateName("abc"))

print(toUpper <<fmap>> validateName("") <<left_ap>> validateAge(18))
print(toUpper <<left_fmap>> validateAge(17) <<ap>> validateName("abc"))

print(curry2(Person) <<fmap>> validateName("abc") <<ap>> Maybe.point(20))

# ZipList test
z1 = ZipList.point(1, 2, 0)
z2 = ZipList.point(4)
z3 = (lambda x: lambda y: x * y) <<fmap>> z1 <<ap>> z2
print(take(z3.values, 10))

# ApplicativeBuilder test
print((Some(1) |æ| Some(2) |æ| Some(3))(sum))
print((Some(1) |æ| Nil() |æ| Some(3))(sum))

# FutureM test
async def task1(x, y):
    await asyncio.sleep(1)
    return x, y

async def task2(x, y):
    await asyncio.sleep(2)
    return 2 + x, 2 + y

async def task3(x, y):
    await asyncio.sleep(3)
    return 3 * x, 3 * y

async def main():
    monad = FutureM.point(lambda: task1(4, 5))
    composed = monad.bind(lambda x: FutureM.point(lambda: task2(*x)))
    result = await composed.unwrap()
    print(result)
    result2 = await monad.map(lambda x: lambda: task3(*x)).unwrap()
    print(result2)
    
    coro1 = monad.then(task2).then(task3)
    coro2 = monad.then(task3).then(task2)
    print(await coro1.unwrap())
    print(await coro2.unwrap())

asyncio.run(main())
